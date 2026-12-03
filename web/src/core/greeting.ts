/** core/: pure logic. No I/O, no env, no imports from adapters/ or app/ (enforced by dependency-cruiser). */
export interface Profile {
  name: string;
  visits: number;
}

export const greeting = (profile: Profile): string =>
  profile.visits === 0 ? `Welcome, ${profile.name}.` : `Welcome back, ${profile.name} (visit ${profile.visits + 1}).`;
