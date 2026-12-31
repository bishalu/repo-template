# Architecture

## Layers

The code has three layers. Imports only go down this list.

| Layer | What belongs there |
|---|---|
| `app/` | Starts the program: reads the settings, builds the adapters and calls core. Nothing imports it. |
| `adapters/` | Talks to the outside world, and checks what comes back against a schema. |
| `core/` | Your logic and types. It takes values and returns values: no files, network, settings, clock or logging. |

Keeping `core/` free of all that means you can test your logic without a server, a database or a fake clock.

- Python: the layers are in `src/repo_template/`. `import-linter` checks them, and [`.importlinter`](../.importlinter) lists the imports `core/` may not use.
- TypeScript: the layers are in `web/src/`. `dependency-cruiser` checks them ([`.dependency-cruiser.cjs`](../.dependency-cruiser.cjs)): `core/` may import only itself and `zod`. ESLint also refuses `fetch` and `process` there.

These checks read imports and a few global names, so they don't see everything. A call to a built-in, such as `open()` in
Python or `Date.now()` in TypeScript, still gets through. Look for those in review.

If a boundary is wrong for your project, change the check in the same commit and say why.

## One place for each of these

- Python: settings are read in `src/repo_template/settings.py`, and logs go through `logging.getLogger(__name__)`.
- TypeScript: settings are read in `web/src/config/settings.ts`, and logs go through `createLogger` in `web/src/lib/log.ts`.
