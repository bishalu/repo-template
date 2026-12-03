# Lint rules

| Source | Where | Docs |
|---|---|---|
| lintel (shared, pinned tag) | `node_modules/lintel`, `.lint-config/` (submodule) | each error links its README |
| repo-specific | `tools/lint/<rule>/` | `tools/lint/<rule>/README.md` |
| boundaries | `.dependency-cruiser.cjs`, `[tool.importlinter]` | [architecture.md](../architecture.md#layers) |

## Baselines (existing violations, only shrink)
This template ships `eslint-suppressions.json` and `lintel-baseline.json` empty, and they stay that way.
`./scripts/check` fails if either grows, is deleted, or if new code gains a `noqa` / `eslint-disable` / `@ts-*` comment.
After fixing a baselined violation: `npx eslint . --prune-suppressions` and `lintel_check.py --prune-baseline`.
Adopting lintel in an older repo: [lintel baselines](https://github.com/bishalu/lintel/blob/v0.1.0/python/README.md#baselines).

New code never goes into a baseline. Fix it, or change the rule in lintel with a reason.

## Upgrading lintel
Bump `lintel` in package.json **and** `git -C .lint-config checkout <tag>` to the same tag, run `./scripts/check`, commit both.
`./scripts/check` fails if the two pins differ.
