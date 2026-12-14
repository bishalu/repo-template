# repo-template

Starting point for new repos, with the checks already wired: [lintel](https://github.com/bishalu/lintel) rules,
type checks, layer boundaries, dead-code detection and tests, behind one gate (`./scripts/check`) that the git
hooks run at commit and push. No hosted CI, by design: the hooks are the gate, and there are no Actions minutes to
spend. Recurring corrections become checks through [`/correct`](.claude/skills/correct/SKILL.md).

## Use
1. `gh repo create <owner>/<name> --private --template bishalu/repo-template --clone`
2. `git submodule update --init` (lintel, pinned in `.lint-config/`)
3. `npm install`, `uv sync` and `./scripts/check --install` (lintel's commit and push hooks, and the pinned tools)
4. Rename `repo_template` / `repo-template`, then delete the stack you don't use:
   - **TS only:** delete `pyproject.toml`, `uv.lock`, `ruff.toml`, `pyrightconfig.json`, `.importlinter`, `src/`, `tests/`,
     and skip `uv sync`. Keep `uv` and `python3`, which run the gate.
   - **Python only:** delete `package.json`, `eslint.config.js`, `tsconfig.json`, `knip.json`, `.dependency-cruiser.cjs`,
     `web/`, `tools/`.
   - Each stack's steps in `lintel.toml` run only when its manifest exists, so the other stack's are skipped; delete
     them there too to keep it short. Deleting lint config and editing `lintel.toml` are owner commits
     (`LINTEL_OWNER=1`).
   - **Other stacks:** swap `lintel/node` in `eslint.config.js` for `lintel/react`, `lintel/next` or `lintel/astro`.

## lintel
lintel is public, so the `.lint-config` submodule needs no credentials or token. It is the one pin: npm reads
lintel from it (`"lintel": "file:.lint-config"`). Upgrading: [docs/rules/README.md](docs/rules/README.md#upgrading-lintel).

## Claude Code
`.claude/` ships lintel's guard, a hook that refuses agent commands which skip the gate (`--no-verify`, `SKIP=`,
`core.hooksPath`, `LINTEL_OWNER`), deny rules on lint-config files, and the [`/correct`](.claude/skills/correct/SKILL.md)
skill (MIT, from Lauren Tan's pstack). The guard needs `python3` 3.11 or later on PATH; without it every Bash call is
blocked.
