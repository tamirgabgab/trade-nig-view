import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import type { LeaderboardRun } from '../api/leaderboard.ts';
import { LeaderboardStatus } from './LeaderboardStatus.tsx';
import { setSymbolNames } from './symbolName.ts';

it('lists the symbols left out by their short names, an unknown one as typed (FL1)', () => {
  setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
  const run = { status: 'stopped', skipped: { '^GSPC': 'no bars', NOPE: 'Unknown symbol' } };
  render(<LeaderboardStatus run={run as unknown as LeaderboardRun} />);
  expect(screen.getByText('Not loaded: SPX (no bars); NOPE (Unknown symbol)')).toBeVisible();
});
