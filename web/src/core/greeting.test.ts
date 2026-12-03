import { describe, expect, it } from 'vitest';
import { greeting } from './greeting.js';

describe('greeting', () => {
  it('welcomes a first visit', () => expect(greeting({ name: 'Ada', visits: 0 })).toBe('Welcome, Ada.'));
  it('counts return visits', () => expect(greeting({ name: 'Ada', visits: 2 })).toBe('Welcome back, Ada (visit 3).'));
});
