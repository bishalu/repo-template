// Shared rules come from lintel (pinned tag); repo-specific rules from tools/lint. See docs/rules/.
import node from 'lintel/node';
import repoRules from './tools/lint/index.js';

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
      'lintel/model-id-registry': ['warn', { registryFiles: ['web/src/lib/models.ts'] }],
    },
  },
  ...repoRules,
];
