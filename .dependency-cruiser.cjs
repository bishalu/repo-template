/** Layer boundaries for web/src. Each rule's comment is what the developer sees: it says what to do instead. */
module.exports = {
  forbidden: [
    {
      name: 'core-is-pure',
      severity: 'error',
      comment: 'core/ may import only itself and zod: move I/O into adapters/ and pass data in as arguments. See docs/architecture.md#layers',
      from: { path: '^web/src/core/', pathNot: '[.]test[.]ts$' },
      to: { pathNot: '^web/src/core/|(^|/)node_modules/zod/' },
    },
    {
      name: 'adapters-do-not-import-app',
      severity: 'error',
      comment: 'adapters/ are called by app/, never the reverse: pass what the adapter needs as a parameter. See docs/architecture.md#layers',
      from: { path: '^web/src/adapters' },
      to: { path: '^web/src/app' },
    },
    {
      name: 'no-circular',
      severity: 'error',
      comment: 'Circular import: extract the shared piece into the lower layer (core/ or lib/). See docs/architecture.md#layers',
      from: {},
      to: { circular: true },
    },
  ],
  options: {
    doNotFollow: { path: 'node_modules' },
    tsConfig: { fileName: 'tsconfig.json' },
    tsPreCompilationDeps: true,
    enhancedResolveOptions: { extensions: ['.ts', '.js'] },
  },
};
