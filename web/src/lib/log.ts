/** The one logger. Everything else imports it; only this file may touch console. */
export const LEVELS = ['debug', 'info', 'warn', 'error'] as const;
type Level = (typeof LEVELS)[number];
type Fields = Record<string, unknown>;

export const createLogger = (minLevel: Level) => {
  const write = (level: Level, message: string, fields: Fields = {}): void => {
    if (LEVELS.indexOf(level) < LEVELS.indexOf(minLevel)) return;
    console[level](JSON.stringify({ level, message, ...fields, at: new Date().toISOString() }));
  };
  return {
    info: (message: string, fields?: Fields): void => write('info', message, fields),
    error: (message: string, fields?: Fields): void => write('error', message, fields),
  };
};
