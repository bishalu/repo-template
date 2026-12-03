/** app/: composition root. Wires settings, adapters and core together; nothing imports app/. */
import { fetchProfile } from '../adapters/profiles.js';
import { loadSettings } from '../config/settings.js';
import { greeting } from '../core/greeting.js';
import { createLogger } from '../lib/log.js';

const main = async (): Promise<void> => {
  const settings = loadSettings();
  const log = createLogger(settings.LOG_LEVEL);
  const profile = await fetchProfile(settings.API_BASE_URL, process.argv[2] ?? 'me');
  log.info(greeting(profile));
};

main().catch((error: unknown) => {
  createLogger('error').error('main failed', { error: String(error) });
  process.exitCode = 1;
});
