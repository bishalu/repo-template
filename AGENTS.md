# AGENTS.md

A map of this repo. The rules are in the checks: if `./scripts/check` passes, you have followed them.

## Commands
| Do | Run |
|---|---|
| Set up a clone: checks | `git submodule update --init && ./scripts/check --install` |
| Set up a clone, Python: | `uv sync` |
| Set up a clone, TypeScript: | `npm install` |
| **Before you say "done"** | `git add <your files> && ./scripts/check` |
| Python: run it | `APP_API_BASE_URL=... APP_DATA_ROOT=... uv run python -m repo_template.app.main <id>` |
| Python: tests only | `uv run pytest -q` |
| TypeScript: run it | `API_BASE_URL=... npm run start:web -- <id>` |
| TypeScript: tests only | `npm run test:web` |

## Where things are
- Layers, and where settings and logging live: [docs/architecture.md](docs/architecture.md)
- What the checks are, exceptions and upgrades: [docs/rules/README.md](docs/rules/README.md)
- What runs at commit and push: [`lintel.toml`](lintel.toml)

## When a check blocks you
Read the error. It says what to do instead, and links to the reason. Then fix the code.

Exceptions, lint settings, the gate and hooks need the owner, who approves them with `LINTEL_OWNER=1`. Agents never set
it, and never skip the hooks. If a rule is wrong, say so. If the guard says this session inherited `LINTEL_OWNER`, stop:
the owner has to restart Claude from a shell without it.

## When the owner corrects you
A mistake that has happened twice becomes a check, not a sentence here. Run [`/correct`](.claude/skills/correct/SKILL.md).

## Rules
Only `/correct` edits this table. If nothing enforces a rule, find a check that can. If its mistake can no longer
happen, delete the rule.

| Rule | Mistake it stops | Enforced by |
|---|---|---|
| Only the settings module reads the environment | a missing variable gets a default, and the wrong config runs | `no-silent-config-fallback` |
| Run the code as an installed package | `sys.path` changes that work from one folder only | `no-sys-path-hacks` |
| Data locations come from settings | a path that exists on one machine | `no-hardcoded-data-paths` |
| Check external data where it comes in | raw JSON that fails far from the cause | `validate-external-data` |
| Model names live in one list | model names spread around the code | `model-id-registry` |
| Use the project's logger | `print` and `console` output with no level | `one-logger` |
| `app` imports `adapters` and `core`, never the reverse | logic that can't be tested without a network | the [layer checks](docs/architecture.md#layers) |
| Match processes by an exact pattern | `pkill -f` on one word stopping other programs | `anchored-process-match` |
| Exceptions have a reason, an end date and approval | a check switched off to make it pass | lintel's `baseline_guard.py` |
| Don't skip the hooks | `--no-verify`, or hooks that were never installed | the push hook, the agent guard and GitHub |
| Docs stay correct | dead links, or a `CLAUDE.md` that doesn't load this file | lintel's `doc_check.py` |
