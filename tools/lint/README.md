# tools/lint

Rules that only make sense in this repo. Each rule is `tools/lint/<rule-name>/` with:

- `rule.js`: an ESLint rule whose message says what to do instead and links its README
- `rule.test.js`: RuleTester cases, starting from a **real** bad example from this repo
- `README.md`: why it exists and what to do instead

Register it in `index.js`. `scripts/check` runs the tests. When a second repo needs the rule, move it to lintel.
