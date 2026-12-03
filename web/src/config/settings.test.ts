import { describe, expect, it } from 'vitest';
import { loadSettings } from './settings.js';

describe('loadSettings', () => {
  it('fails loudly when a required value is missing', () => expect(() => loadSettings({})).toThrow(/API_BASE_URL/));
  it('applies declared defaults', () =>
    expect(loadSettings({ API_BASE_URL: 'https://api.example.com' }).LOG_LEVEL).toBe('info'));
});
