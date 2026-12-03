// Repo-specific lint rules. Same shape as lintel: tools/lint/<rule>/{rule.js, rule.test.js, README.md}.
// Register each rule in `plugin.rules` and switch it on below. A rule used by 2+ repos moves to lintel.
const plugin = { meta: { name: 'repo' }, rules: {} };

export default [{ name: 'repo/rules', files: ['web/**/*.{ts,tsx,js}'], plugins: { repo: plugin }, rules: {} }];
