"""Run: python tests/test_manager.py   (uses a fake home folder; touches nothing real)"""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "skill-manager"
SCRIPT = SKILL / "manager.py"
T = Path(tempfile.mkdtemp(prefix="skill-manager-test-")).resolve()
HOME = T / "home"
CFG = HOME / ".claude"
BASE = {**os.environ, "HOME": str(HOME), "USERPROFILE": str(HOME), "CLAUDE_CONFIG_DIR": str(CFG),
        "SKILL_MANAGER_HOME": str(HOME / ".skill-manager"), "CLAUDECODE": "1"}


def run(*args, ok=True, stdin=None, **env):
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", input=stdin, env={**BASE, **env})
    assert (r.returncode == 0) == ok and "Traceback" not in r.stderr, (args, r.returncode, r.stdout, r.stderr)
    return r.stdout + r.stderr


def skill(folder, desc):
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\ndescription: >\n  {desc}\n---\nbody", encoding="utf-8")
    return folder


def snapshot(p):
    return {f.relative_to(p).as_posix(): f.read_bytes() if f.is_file() else None for f in p.rglob("*")}


def plan(**kw):
    f = T / "plan file.json"
    f.write_text(json.dumps(kw), encoding="utf-8")
    return f


big = T / "plug"
alpha, _ = skill(big / "skills" / "alpha", "testing python"), skill(big / "skills" / "beta", "cooking")
mine = skill(CFG / "skills" / "mine", "personal python helper")
(big / ".claude-plugin").mkdir()
(big / ".claude-plugin" / "plugin.json").write_text('{"name": "big"}')
(CFG / "plugins").mkdir()
(CFG / "plugins" / "installed_plugins.json").write_text(json.dumps({"plugins": {"big@m": [{"installPath": str(big)}]}}))
(CFG / "settings.json").write_text('{"enabledPlugins": {"big@m": true}}')

out = run("scan", "python")
assert "3 local skills, 2 match" in out and "big:alpha" in out and "cooking" not in out, out

proj = T / "proj"
(proj / ".claude").mkdir(parents=True)
settings = proj / ".claude" / "settings.local.json"
ORIGINAL = b'{"permissions": {"allow": ["Bash(ls)"]},\r\n     "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}]}}'
settings.write_bytes(ORIGINAL)
start = snapshot(proj)

# Bad plans change nothing.
for bad in ({"skills": [{"path": str(alpha), "reason": ""}]}, {"disable_plugins": ["nope@x"]}, {"hide": ["big:alpha"]},
            {"skills": [{"path": str(T), "reason": "x"}]}, {"typo": []}):
    run("apply", proj, plan(**bad), ok=False)
    assert snapshot(proj) == start, bad
run("apply", T / "missing", plan(), ok=False)

good = plan(skills=[{"path": str(alpha), "reason": "r1"}, {"path": str(mine), "reason": "r2"}],
            disable_plugins=["big@m"], hide=["mine"])
out = run("apply", proj, good)
assert "copied: alpha" in out and "already available: mine" in out, out
cfg = json.loads(settings.read_text())
assert cfg["enabledPlugins"] == {"big@m": False} and cfg["permissions"] and len(cfg["hooks"]["Stop"]) == 2
run("apply", proj, good, ok=False)  # alpha is already there


# Usage: Claude-loaded, typed, other prompt, nothing used.
def hook(kind, prompt="p1", **kw):
    event = {"hook_event_name": kind, "session_id": "s", "prompt_id": prompt, "cwd": str(proj), **kw}
    return run("hook", stdin=json.dumps(event), CLAUDE_PROJECT_DIR=str(proj))


hook("PostToolUse", tool_name="Skill", tool_input={"skill": "alpha"})
hook("UserPromptExpansion", expansion_type="slash_command", command_name="other")
hook("PostToolUse", "p2", tool_name="Skill", tool_input={"skill": "alpha"})
assert json.loads(hook("Stop"))["systemMessage"] == "Skills used: alpha, other"
assert hook("Stop", "p3") == ""
note = json.loads(hook("SessionStart"))["hookSpecificOutput"]["additionalContext"]
assert "- alpha: r1" in note and "- mine: r2" in note
out = run("report", proj)
assert "alpha | 2 |" in out and "never used: mine" in out, out

# Exact undo, edit protection, and undo after the user changed settings.
run("undo", proj)
assert snapshot(proj) == start
run("apply", proj, good)
(proj / ".claude/skills/alpha/SKILL.md").write_text("edited")
assert "alpha" in run("undo", proj, ok=False) and (proj / ".claude/skills/alpha").exists()
cfg = json.loads(settings.read_text())
cfg["model"] = "x"
settings.write_text(json.dumps(cfg))
run("undo", proj, "--force")
assert json.loads(settings.read_text()) == {**json.loads(ORIGINAL), "model": "x"}

# No .claude folder at all; add in two steps; remove one.
bare = T / "bare"
bare.mkdir()
run("apply", bare, plan(disable_plugins=["big@m"]))
run("apply", bare, plan(skills=[{"path": str(alpha), "reason": "r"}]))
run("remove", bare, "alpha")
assert not (bare / ".claude/skills").exists()
run("undo", bare)
assert snapshot(bare) == {}

# The home folder is never treated as a project, for any agent.
for agent in ("claude-code", "antigravity", "shared"):
    assert "GLOBAL" in run("apply", "--agent", agent, HOME, plan(), ok=False)

# Links are saved outside the skill folder, cleaned up, and checked.
run("sources", "add", "https://github.com/Foo/bar.git")
run("sources", "add", "foo/bar")
assert run("sources").split() == ["Foo/bar"]
assert (HOME / ".skill-manager" / "sources.txt").exists() and not (SKILL / "sources.txt").exists()
run("sources", "remove", "foo/BAR")
assert "no extra sources" in run("sources")
for bad in ("--upload-pack=x", "../x", "https://evil.com/a/b", "a/b/c"):
    run("fetch", "--", bad, ok=False)
    run("sources", "--", "add", bad, ok=False)

# Search matches from the start of words: "ui" must not find "build".
skill(CFG / "skills" / "builder", "build things")
assert " 0 match" in run("scan", "ui")

# The hook Claude Code will really run works, and stays silent once the skill is deleted.
gone = T / "copy of skill-manager"
shutil.copytree(SKILL, gone)
live = T / "live"
live.mkdir()
subprocess.run([sys.executable, str(gone / "manager.py"), "apply", str(live), str(plan())], env=BASE, check=True, capture_output=True)
entry = json.loads((live / ".claude/settings.local.json").read_text())["hooks"]["Stop"][0]["hooks"][0]


def fire(**event):
    return subprocess.run([entry["command"], *entry["args"]], input=json.dumps({"session_id": "s", "prompt_id": "p", **event}),
                          text=True, capture_output=True, env={**BASE, "CLAUDE_PROJECT_DIR": str(live)})


fire(hook_event_name="PostToolUse", tool_name="Skill", tool_input={"skill": "alpha"})
assert "Skills used: alpha" in fire(hook_event_name="Stop").stdout
shutil.rmtree(gone)
r = fire(hook_event_name="Stop")
assert (r.returncode, r.stdout, r.stderr) == (0, "", ""), r

# A project set up by the first version: still logs, is upgraded by apply, and undoes exactly.
old = T / "old"
old.mkdir()
run("apply", old, plan())
f, m = old / ".claude/settings.local.json", old / ".claude/skill-manager/manifest.json"
cfg, man = json.loads(f.read_text()), json.loads(m.read_text())
for groups in cfg["hooks"].values():
    groups[0]["hooks"][0]["args"] = ["C:/x/skill-manager/manager.py", "hook"]
man["written"] = json.dumps(cfg)
f.write_text(man["written"])
m.write_text(json.dumps(man))
run("apply", old, plan())
cfg = json.loads(f.read_text())
assert all(len(g) == 1 and g[0]["hooks"][0]["args"][-1] == "skill-manager-hook" for g in cfg["hooks"].values()), cfg
run("undo", old)
assert snapshot(old) == {}

# Other agents: copies go to .agents/skills, no settings are touched, Claude-only options are refused.
common = skill(HOME / ".agents" / "skills" / "common", "shared python skill")
anti = skill(HOME / ".gemini" / "config" / "skills" / "anti", "antigravity python skill")
out = run("scan", "--agent", "shared", "python", "testing")
for name, copied in (("common", False), ("anti", True), ("mine", True), ("big:alpha", True)):
    line = next(x for x in out.splitlines() if x.startswith(name + " |"))
    assert ("would be copied" in line) == copied, line
plug = skill(HOME / ".gemini/config/plugins/p/skills/plugged", "antigravity plugin python skill")
out = run("scan", "--agent", "antigravity", "python")
for name in ("anti", "common", "plugged"):
    assert "would be copied" not in next(x for x in out.splitlines() if x.startswith(name + " |"))
other = T / "other"
other.mkdir()
assert run("--agent", "shared", "scan", "python") == run("scan", "--agent", "shared", "python")
for bad in ({"hide": ["common"]}, {"disable_plugins": ["big@m"]}):
    run("apply", "--agent", "shared", other, plan(**bad), ok=False)
picks = [{"path": str(p), "reason": "r"} for p in (common, anti, mine, alpha)]
run("apply", "--agent", "shared", other, plan(skills=picks))
assert sorted(p.name for p in (other / ".agents/skills").iterdir()) == ["alpha", "anti", "mine"]
assert not (other / ".claude").exists() and "only tracked in Claude Code" in run("report", "--agent", "shared", other)
run("apply", "--agent", "antigravity", other, plan(), CLAUDECODE="")  # same folder, second setup
assert run("scan", "python", CLAUDECODE="").splitlines()[2].startswith("common |")  # default outside Claude Code

# Undo everywhere before uninstalling. A protected project is reported and the rest are still undone.
(other / ".agents/skills/mine/SKILL.md").write_text("edited")
out = run("undo", "--all", ok=False)
assert "edited" in out and snapshot(live) == {}
run("undo", "--all", "--force")
assert snapshot(other) == {} and json.loads((HOME / ".skill-manager/projects.json").read_text()) == {"projects": []}

# SKILL.md follows the Agent Skills specification.
head = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
field = dict(re.findall(r"^([\w-]+): (.*)$", head, re.M))
assert field["name"] == SKILL.name and len(field["description"]) <= 1024 and len(field["compatibility"]) <= 500
shutil.rmtree(T)
print("all passed")
