# Architecture

## Layers

Same three layers in both stacks. Arrows point the only way imports may go.

```
app/  ──▶  adapters/  ──▶  core/
 │                          ▲
 └──────────────────────────┘
```

| Layer | Python `src/repo_template/` | TS `web/src/` | May do |
|---|---|---|---|
| core | `core/` | `core/` | Pure logic and domain types. No I/O, env, clock or network. |
| adapters | `adapters/` | `adapters/` | Talk to the outside world; **validate external data here** with a schema. |
| app | `app/` | `app/` | Composition root: read settings, build adapters, call core. Nothing imports app. |

Cross-cutting single modules: `settings.py` / `config/settings.ts` (the only env reader), `log.ts` /
`logging.getLogger` (the only logger), `models.py` / `lib/models.ts` (the only place model IDs are named).

**Enforced by:** `import-linter` (`[tool.importlinter]` in pyproject.toml) and dependency-cruiser
(`.dependency-cruiser.cjs`). If a boundary feels wrong, change the contract in the same PR and say why. Don't route
around it.
