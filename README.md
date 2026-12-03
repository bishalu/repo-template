# repo-template

Starting point for new repos, with the checks already wired: [lintel](https://github.com/bishalu/lintel) rules,
type checks, layer boundaries, dead-code detection and tests, behind one gate (`./scripts/check`) that the
pre-commit hook runs. No hosted CI, by design: the hook is the gate, and there are no Actions minutes to spend.

## Use
1. `gh repo create <owner>/<name> --private --template bishalu/repo-template --clone`
2. `git submodule update --init` (Python rules, pinned lintel tag in `.lint-config/`)
3. `npm install` (also installs the Husky hook) and `uv sync`
4. Rename `repo_template` / `repo-template`, then delete the stack you don't use:
   - **TS only:** delete `pyproject.toml`, `ruff.toml`, `pyrightconfig.json`, `src/`, `tests/`, `.pre-commit-config.yaml`.
   - **Python only:** delete `package.json`, `eslint.config.js`, `tsconfig.json`, `knip.json`, `.dependency-cruiser.cjs`,
     `web/`, `tools/`, `.husky/`; run `uvx pre-commit install` instead.
   - **Other stacks:** swap `lintel/node` in `eslint.config.js` for `lintel/react`, `lintel/next` or `lintel/astro`.

## lintel
lintel is public, so `npm install` (git+https) and the `.lint-config` submodule need no credentials or
token. There is no hosted CI: the pre-commit hook is the gate.
