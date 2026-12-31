/** core/: pure logic. It imports no I/O, settings or outer layers (docs/architecture.md). */
export interface Profile {
  name: string;
  visits: number;
}

export const greeting = (profile: Profile): string =>
  profile.visits === 0 ? `Welcome, ${profile.name}.` : `Welcome back, ${profile.name} (visit ${profile.visits + 1}).`;
