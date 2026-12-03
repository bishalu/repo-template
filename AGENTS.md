# AGENTS.md

Map of this repo. Rules live in checks, not here: if `./scripts/check` passes, the conventions are met.

## Commands
| Do | Run |
|---|---|
| Set up | `npm install && uv sync && git submodule update --init` |
| **Before saying "done"** | `./scripts/check` (lint, types, boundaries, dead code, tests; the pre-commit hook runs the same) |
| Run the service | `APP_API_BASE_URL=... APP_DATA_ROOT=... uv run python -m repo_template.app.main <id>` |
| Run the web entry | `API_BASE_URL=... npm run start:web -- <id>` |
| Python tests only | `uv run pytest -q` |
| TS tests only | `npx vitest run` |

## Where things live
- Layers and import boundaries: [docs/architecture.md](docs/architecture.md)
- Lint rules, baselines, upgrading lintel: [docs/rules/README.md](docs/rules/README.md)
- Repo-specific lint rules: [tools/lint/](tools/lint/README.md)
- Settings (the only env reader): `src/repo_template/settings.py`, `web/src/config/settings.ts`
- Logger: `logging.getLogger(__name__)`, `createLogger` in `web/src/lib/log.ts`

## When a check blocks you
Read the error. It says what to do instead and links the rule's README. Don't add suppressions, `noqa`,
`eslint-disable` or baseline entries for new code, and never set `LINTEL_ADOPT`. If the rule is wrong, say so in the PR
so it gets fixed in lintel.
