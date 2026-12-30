# skill-manager

You have hundreds of skills installed and can't remember what half of them do. There are thousands more online. Which ones would help with *this* project?

Ask your agent:

> Which skills would be useful for my project? Next I want to add an MCP server and tests.

`skill-manager` reads the project, searches the skills on your machine and on [skills.sh](https://skills.sh), and proposes a short list. You approve what you want. It sets up only that, in that project only, and can undo it.

## What you get

- **A reason for every skill**, tied to something in your project, plus the runner-up when skills overlap.
- **Local and online search.** Skills from your other agents count too. An online skill is suggested only when it fills a gap or is clearly better.
- **A review before you decide.** The agent downloads each online skill without running it, reads it, and tells you what it found. The files installed are the ones it reviewed.
- **Nothing changes until you approve.**
- **Undo.** Copied skills are removed and your settings file is put back. If you edited a copied skill, it asks first.

In Claude Code you also get:

- a short reminder of your chosen skills at the start of each session, so Claude really uses them. In a small test on one project, matching skills loaded for 0 of 2 requests without it and 3 of 3 with it
- a `Skills used: ...` notice after each reply that used a skill, and a usage report for the project
- large plugins switched off, or personal skills hidden, for one project only

## Install

```bash
npx skills add AbdelrahmanAbdelhay/skill-manager -g
```

Needs Python 3.9+ and Git. Searching skills.sh also needs Node.js.

### Claude Code: add this if you have many skills

When many skills are installed, Claude Code shortens its skill list, and Claude may see only the name `skill-manager` with no description. It then answers from memory instead of using the skill. On a machine with about 500 skills it started for 0 of 6 relevant questions without this text and 6 of 6 with it. Add it to `~/.claude/CLAUDE.md`, or let the skill offer to:

```markdown
# skill-manager
When the user asks which skills would help a project, wants to find, add, remove or undo project skills, asks which skills were used, or gives a link to search for skills, load the `skill-manager` skill first. The visible skill list is incomplete, so do not answer from it.
```

You can always start it yourself with `/skill-manager`.

## Use

| Say | What happens |
|---|---|
| "Which skills would be useful for my project?" | Recommendations, then setup if you approve |
| "Search this link for skills too: ..." | Saves a GitHub repo as an extra source for all your projects |
| "Which skills were used in this project?" | Usage report (Claude Code) |
| "Remove the X skill from this project" | Takes one out |
| "Undo everything skill-manager did" | Reverses the setup |

Start a new session after setup so the changes take effect.

## Supported agents

| Agent | Status |
|---|---|
| Claude Code | Tested, all features |
| Antigravity | Tested: recommend, review, set up, undo. No usage tracking |
| Codex, Cursor, Gemini CLI, OpenCode, GitHub Copilot | Should work through the shared `.agents/skills` folder. **Not tested yet.** No usage tracking |

Usage tracking needs hooks that report which skill was loaded. In agents where that isn't available, the skill says so instead of guessing. The file work is tested on Windows, macOS and Linux; the full conversations were tested on Windows only.

## What it changes

| Where | What |
|---|---|
| `.claude/skills/` or `.agents/skills/` in the project | Copies of the skills you approved |
| `.claude/settings.local.json` in the project | Claude Code only: hooks for the reminder and usage tracking, plugins you switched off, skills you hid |
| `skill-manager/` next to the project's `skills/` folder | What was added and why, and the usage log. Ignored by Git |
| `~/.skill-manager/` | Your extra sources and the list of projects it set up |

It refuses to run on your home folder, where those files would be global.

The usage log holds skill names, times and session IDs, never your prompts. It stays on your machine. Searches send general keywords to skills.sh, and the `skills` command has its own anonymous telemetry, which `DISABLE_TELEMETRY=1` turns off.

## Limits

- **The review is a careful read by an AI, not a security guarantee.** Look at the source before approving a skill from someone you don't know.
- Copied skills don't update themselves.
- Only GitHub repositories can be used as sources.
- Switching a plugin off also switches off its hooks, agents and commands in that project.

## Uninstall

Ask your agent to "undo skill-manager in every project", then:

```bash
npx skills remove skill-manager -g
```

## Develop

```bash
python tests/test_manager.py
```

No dependencies. The tests use a temporary home folder. `SKILL.md` holds the judgement; `manager.py` does the file work.

## License

MIT
