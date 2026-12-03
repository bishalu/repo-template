/** adapters/: I/O at the edge. External data is parsed with a schema here, so core/ only sees typed values. */
import { z } from 'zod';
import type { Profile } from '../core/greeting.js';

const ProfileBody = z.object({ name: z.string().min(1), visits: z.number().int().nonnegative() }) satisfies z.ZodType<Profile>;

export const fetchProfile = async (baseUrl: string, id: string): Promise<Profile> => {
  const res = await fetch(new URL(`/profiles/${encodeURIComponent(id)}`, baseUrl));
  if (!res.ok) throw new Error(`profile ${id}: HTTP ${res.status}`);
  return ProfileBody.parse(await res.json());
};
