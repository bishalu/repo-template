# Lint rules

| Source | Where | Docs |
|---|---|---|
| lintel (shared, pinned) | `.lint-config/` (submodule; npm links it as `lintel`) | each error links its README |
| repo-specific | `tools/lint/<rule>/` | `tools/lint/<rule>/README.md` |
| boundaries | `.dependency-cruiser.cjs`, `.importlinter` | [architecture.md](../architecture.md#layers) |

## Hooks
`uvx pre-commit install` installs two hooks from `.pre-commit-config.yaml`. The commit hook runs `./scripts/check` on
what you are committing; the push hook runs `./scripts/check --pre-push`, which also re-checks each pushed commit that
no remote has yet, so a commit made with `--no-verify` is still caught. pre-commit hands the push hook one ref, so push
one branch at a time. `./scripts/check` fails when the hooks are not installed. Claude Code agents get
`.claude/settings.json` on top: a hook that refuses commands which skip the gate, and deny rules on lint config, the
gate and `.git/hooks`. `tools/lint` may only switch on `repo/` rules; lintel's rules and ignores are set in
`eslint.config.js`.

## Baselines and exceptions
This template ships `eslint-suppressions.json` empty and no suppression comments, and it stays that way: new code is
fixed, not baselined. `./scripts/check` fails when a baseline grows or is deleted, when a new suppression comment lacks
`reason=...; until=YYYY-MM-DD` or the owner's approval, when an `until=` date has passed, and when lint config, the gate
or `.claude/` changes without the owner. The owner approves with `LINTEL_OWNER=1 git commit` (and `git push`). Formats
and adoption in an older repo: [lintel baselines](https://github.com/bishalu/lintel/blob/v0.2.2/python/README.md#baselines).

## Upgrading lintel
`git -C .lint-config fetch --tags && git -C .lint-config checkout <tag> && npm install`, run `./scripts/check`, then
the owner commits with `LINTEL_OWNER=1`. The submodule is the one pin: npm reads lintel from it (`file:.lint-config`).
