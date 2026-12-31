// Shared rules come from lintel (pinned tag); repo-specific rules from tools/lint. See docs/rules/.
import node from 'lintel/node';
import repoRules from './tools/lint/index.js';

const REPO_KEYS = new Set(['name', 'files', 'plugins', 'rules']);
const repoOnly = (config) => {
  const outside = [
    ...Object.keys(config).filter((key) => !REPO_KEYS.has(key)),
    ...Object.keys(config.rules ?? {}).filter((id) => !id.startsWith('repo/')),
  ];
  if (outside.length > 0) {
    throw new Error(
      `tools/lint may only switch on repo/ rules, but sets ${outside.join(', ')}. Fix the code instead; a change to ` +
        'shared rules or ignores belongs in eslint.config.js, with the owner. See docs/rules/README.md#lint-rules',
    );
  }
  return config;
};

export default [
  { ignores: ['.lint-config/**', '.venv/**', 'src/**'] },
  ...node,
  {
    name: 'repo/lintel-options',
    files: ['web/**/*.{ts,tsx,js}'],
    rules: {
      'lintel/no-silent-config-fallback': ['error', { settingsFiles: ['web/src/config/settings.ts'] }],
      'lintel/no-hardcoded-data-paths': ['error', { settingsFiles: ['web/src/config/settings.ts'] }],
      'lintel/one-logger': ['error', { loggerFiles: ['web/src/lib/log.ts'] }],
    },
  },
  {
    // The import check cannot see globals.
    name: 'repo/core-is-pure',
    files: ['web/src/core/**/*.ts'],
    rules: {
      'no-restricted-globals': ['error', ...['fetch', 'process'].map((name) => ({
        name, message: 'core/ is pure: do this in adapters/ or app/ and pass the value in. See docs/architecture.md#layers',
      }))],
    },
  },
  ...repoRules.map(repoOnly),
];
