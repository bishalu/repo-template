# Checks

[`lintel.toml`](../../lintel.toml) lists what runs when you commit and push. Most of the lint rules come from
[lintel](https://github.com/bishalu/lintel), which is a submodule in `.lint-config/`. Every project that uses it gets the
same rules, at the version that project chose.

- Rules shared between projects: lintel. Each error links to a page about its rule.
- TypeScript: rules only this project needs go in [`tools/lint/`](../../tools/lint/README.md). They may only switch on `repo/` rules. Lintel's rules are set in `eslint.config.js`.
- Import boundaries: [architecture.md](../architecture.md#layers).

`./scripts/check` checks what you have staged, the same as the commit hook. The push hook checks every commit you push,
and GitHub runs the checks again on each pull request.
[How the gate works](https://github.com/bishalu/lintel/blob/main/docs/gate.md) covers the settings and what it can't stop.

## Exceptions
A new exception needs a reason, an end date and the owner's approval. A change to the lint settings, the gate or
`.claude/` needs the owner's approval too. The owner approves by committing and pushing from their own terminal with
`LINTEL_OWNER=1`. [The formats](https://github.com/bishalu/lintel/blob/main/python/README.md#suppressions) are in
lintel's guide.

## Upgrading lintel
The owner does this, because the new version decides what the checks accept:

```sh
git -C .lint-config fetch origin --tags
git -C .lint-config checkout <tag>
git add .lint-config
./scripts/check --sync-guard
```

- TypeScript: also run `npm install`, because npm reads lintel from the same folder.

Then commit the result with `LINTEL_OWNER=1`.
