# Lint rules

| Source | Where | Docs |
|---|---|---|
| lintel (shared, pinned) | `.lint-config/` (submodule; npm links it as `lintel`) | each error links its README |
| repo-specific | `tools/lint/<rule>/` | `tools/lint/<rule>/README.md` |
| boundaries | `.dependency-cruiser.cjs`, `.importlinter` | [architecture.md](../architecture.md#layers) |

## Hooks
`uvx pre-commit install` installs two hooks from `.pre-commit-config.yaml`, and `./scripts/check --install` installs
the pinned gitleaks. The commit hook runs `./scripts/check` on what you are committing: the staged index, checked in a
temporary worktree, so unstaged edits and untracked files neither fail nor pass it. Run by hand, it judges the staged
index too, so it first asks you to stage what you will commit (`git add <paths>`) and stash or ignore the rest. It
also refuses a `.lint-config` checkout that differs from the staged pin, since lintel runs from it. The push hook runs
`./scripts/check --pre-push`, which also re-checks each pushed commit that no remote has yet, so a commit made with
`--no-verify` is still caught. It refuses uncommitted changes and untracked files when the pushed branch is checked
out. gitleaks scans the staged diff at commit and the pushed commits at push (of a merge, what the merge itself
changed), with the `.gitleaks.toml` and `.gitleaksignore` of the commit it judges, never working-tree copies or
`GITLEAKS_CONFIG` (so `.gitleaks.toml` may not `[extend]` a file by path), and prints only the rule, file, line and
commit of a finding, never the secret. pre-commit hands the push hook one ref, so push one branch at a time.
`./scripts/check` fails when the hooks or gitleaks are not installed, and needs git 2.38 or later. Its own tests:
`python3 -I scripts/check_test.py` (the push hook runs them). Claude Code agents get `.claude/settings.json` on top: a
hook that refuses commands which skip the gate, and deny rules on lint config, the gate and `.git/hooks`. `tools/lint`
may only switch on `repo/` rules; lintel's rules and ignores are set in `eslint.config.js`.

## Baselines and exceptions
This template ships `eslint-suppressions.json` empty and no suppression comments, and it stays that way: new code is
fixed, not baselined. `./scripts/check` fails when a baseline grows or is deleted, when a new suppression comment lacks
`reason=...; until=YYYY-MM-DD` or the owner's approval, when an `until=` date has passed, and when lint config, the gate
or `.claude/` changes without the owner. The owner approves with `LINTEL_OWNER=1 git commit` (and `git push`). Formats
and adoption in an older repo: [lintel baselines](https://github.com/bishalu/lintel/blob/v0.2.3/python/README.md#baselines).

## Upgrading lintel
`git -C .lint-config fetch --tags && git -C .lint-config checkout <tag> && npm install && git add .lint-config
package-lock.json`, then the owner runs `LINTEL_OWNER=1 ./scripts/check` and commits with `LINTEL_OWNER=1`. The
submodule is the one pin: npm reads lintel from it (`file:.lint-config`).
