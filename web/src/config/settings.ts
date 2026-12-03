import { z } from 'zod';
import { LEVELS } from '../lib/log.js';

/** The only module that reads process.env. A missing required value fails at startup, not mid-run. */
const Settings = z.object({
  API_BASE_URL: z.url(),
  LOG_LEVEL: z.enum(LEVELS).default('info'),
});

export const loadSettings = (env: NodeJS.ProcessEnv = process.env): z.infer<typeof Settings> => Settings.parse(env);
