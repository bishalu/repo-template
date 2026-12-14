# AGENTS.md

Map of this repo. Rules live in checks, not here: if `./scripts/check` passes, the conventions are met.

## Commands
| Do | Run |
|---|---|
| Set up | `git submodule update --init && npm install && uv sync && ./scripts/check --install` (once per clone) |
| **Before saying "done"** | `git add <your files> && ./scripts/check` (it checks the staged index; the hooks run the same) |
| Run the service | `APP_API_BASE_URL=... APP_DATA_ROOT=... uv run python -m repo_template.app.main <id>` |
| Run the web entry | `API_BASE_URL=... npm run start:web -- <id>` |
| Python tests only | `uv run pytest -q` |
| TS tests only | `npx vitest run` |

## Where things live
- Layers and import boundaries: [docs/architecture.md](docs/architecture.md)
- Lint rules, baselines, hooks, upgrading lintel: [docs/rules/README.md](docs/rules/README.md)
- The gate: lintel's ([how it works](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#the-gate),
  [hooks](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#hooks)); what it runs here: `lintel.toml`
- Repo-specific lint rules: [tools/lint/](tools/lint/README.md)
- Settings (the only env reader): `src/repo_template/settings.py`, `web/src/config/settings.ts`
- Logger: `logging.getLogger(__name__)`, `createLogger` in `web/src/lib/log.ts`

## When a check blocks you
Read the error: it says what to do instead and links the rule's README. Fix the code. Suppressions, baseline entries,
lint-config, gate (`lintel.toml`, `.gitleaks.toml`) and hook changes need the owner, who approves them with
`LINTEL_OWNER=1`; agents never set it or skip hooks. If a rule is wrong, say so, so it gets fixed in lintel.
If the guard says this session inherited `LINTEL_OWNER`, stop: the owner restarts Claude from a shell without it.
How merges and owner approval are judged, and the threat model (the gate stops accidental and drive-by changes,
not deliberate local subversion): [lintel's Owner approval](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#owner-approval).

## When the owner corrects you
A mistake that happened twice becomes a check, not a sentence here: run [`/correct`](.claude/skills/correct/SKILL.md).
A lesson no check can carry goes to `ce-compound` (`docs/solutions/`).

## Rules
Edited only by `/correct`. Each rule names the real mistake it stops and what enforces it; a rule whose enforcer is
"none" is a repeat to fix at a higher level, and a rule whose mistake can no longer happen is dropped.

| Rule | Mistake it stops | Enforced by |
|---|---|---|
| Only the settings module reads the environment | an env var read with a default, so a missing value runs with the wrong config | Ruff `TID251`, `lintel/no-silent-config-fallback` |
| Run code as an installed package | `sys.path` / `PYTHONPATH` hacks that work from one directory only | Ruff `TID251`, ast-grep `no-sys-path-hacks` |
| Data locations come from settings | absolute machine paths that break on another machine | `lintel/no-hardcoded-data-paths`, ast-grep |
| Validate external data where it enters | raw JSON or responses that fail far from the cause | `lintel/validate-external-data`, ast-grep |
| Model IDs live in one registry | model names scattered and drifting | `model-id-registry` (an error once a registry exists) |
| One logger | `print` / `console` output with no levels | Ruff `T20`, `lintel/one-logger` |
| Layers: app -> adapters -> core | imports in the wrong direction | dependency-cruiser, import-linter |
| Match processes by an anchored pattern | `pkill -f` on a bare word killing other jobs | ast-grep `anchored-process-match` |
| Exceptions carry a reason, an expiry and the owner's approval | a suppression added to turn a check green | `baseline_guard.py` |
| The gate cannot be skipped | `--no-verify`, `SKIP=`, unset hooks | pre-push re-check, `.claude/hooks/guard_bash.py`, hooks check |
| Agent docs stay loaded and live | a CLAUDE.md that never loads AGENTS.md, dead links | `doc_check.py` |
