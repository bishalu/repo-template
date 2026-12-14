# Lint rules

| Source | Where | Docs |
|---|---|---|
| lintel (shared, pinned) | `.lint-config/` (submodule; npm links it as `lintel`) | each error links its README |
| repo-specific | `tools/lint/<rule>/` | `tools/lint/<rule>/README.md` |
| boundaries | `.dependency-cruiser.cjs`, `.importlinter` | [architecture.md](../architecture.md#layers) |

## Hooks
The gate is lintel's: `scripts/check` is lintel's stub, byte for byte, and [`lintel.toml`](../../lintel.toml) names
what it runs here beyond lintel's own checks: ast-grep, each stack's steps when its manifest exists, and at push this
repo's gate tests (`python3 -I scripts/check_test.py`). `./scripts/check --install` writes lintel's git hooks (every
worktree shares them), the vendored agent guard and the pinned tools, gitleaks included. The commit hook judges the
staged snapshot and the push hook each pushed commit, in a temporary tree, so unstaged edits, untracked files and a
working-tree `lintel.toml` neither fail nor pass them. A linked worktree whose own `.lint-config` is empty uses the
main worktree's when that is a clean checkout of the same pin. Every pushed ref is checked, so pushing several branches
at once is fine. gitleaks reads only the `.gitleaks.toml` and `.gitleaksignore` of the commit it judges, and ignores
`gitleaks:allow` comments: build secret-shaped test fixtures at run time. Details:
[the gate](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#the-gate), [hooks](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#hooks), and merges, owner approval and the threat model in
[owner approval](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#owner-approval).

A clone still on the pre-commit framework (`.pre-commit-config.yaml` stays until every clone has switched) runs the
gate through it, which refuses until the owner runs `pre-commit uninstall`, then `./scripts/check --install`
([migrating a repo](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#migrating-a-repo)). Claude Code agents get `.claude/settings.json` on top: lintel's guard,
which refuses commands that skip the gate, and deny rules on lint config, the gate and `.git/hooks`. `tools/lint` may
only switch on `repo/` rules; lintel's rules and ignores are set in `eslint.config.js`.

## Baselines and exceptions
This template ships `eslint-suppressions.json` empty and no suppression comments, and it stays that way: new code is
fixed, not baselined. `./scripts/check` fails when a baseline grows or is deleted, when a new suppression comment lacks
`reason=...; until=YYYY-MM-DD` or the owner's approval, when an `until=` date has passed, and when lint config, the
gate (`scripts/check`, `lintel.toml`, `.gitleaks.toml`, `.gitleaksignore`) or `.claude/` changes without the owner.
The owner approves with `LINTEL_OWNER=1 git commit` (and `git push`). Formats and adoption in an older repo:
[lintel baselines](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#baselines).

## Upgrading lintel
The owner checks out a published release in `.lint-config` (`git -C .lint-config fetch origin --tags && git -C
.lint-config checkout <tag>`), runs `./scripts/check --sync-guard` and `npm install`, stages `.lint-config`,
`scripts/check`, `.claude/hooks/guard_bash.py` and `package-lock.json`, and commits with `LINTEL_OWNER=1`. The old pin
judges the bump: [upgrading lintel](https://github.com/bishalu/lintel/blob/v0.3.0/python/README.md#upgrading-lintel).
The submodule is the one pin: npm reads lintel from it (`file:.lint-config`).
