import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import { DEFAULT_COSTS } from '../api/backtest.ts';
import type { WatchlistQuery, WatchlistRun } from '../api/watchlistRuns.ts';
import { DEFAULT_CALC } from '../store/calcSettings.ts';
import { SectorResults } from './SectorResults.tsx';
import { setSymbolNames } from './symbolName.ts';

it("names a sector's symbols and its benchmark by their short names (FL1)", () => {
  setSymbolNames([
    { symbol: '^GSPC', display: 'SPX' },
    { symbol: 'TA35.TA', display: 'TA35' },
  ]);
  const portfolio = {
    strategy: { total_return: 0.05 },
    interest: 0.01,
    buy_and_hold: { cagr: 0.07 },
    time: ['2015-01-02', '2015-01-05'],
    equity: [100_000, 104_000],
    buy_and_hold_equity: [100_000, 101_000],
  };
  const sector = {
    sector: 'Indexes',
    symbols: ['^GSPC', 'TA35.TA'],
    benchmark: 'TA35.TA',
    attribution: [{ share: 0.04, allocations: 3, skipped: 0 }],
    portfolios: [portfolio],
  };
  const run = { interval: '1D', symbols: [], portfolios: [portfolio], sectors: [sector] };
  render(
    <SectorResults
      run={run as unknown as WatchlistRun}
      query={
        {
          settings: { ...DEFAULT_COSTS, calc: { ...DEFAULT_CALC, risk_free_pct: 2 } },
        } as WatchlistQuery
      }
      parity={false}
      height={240}
      zone="UTC"
    />,
  );
  expect(screen.getByTitle('SPX, TA35')).toBeVisible();
  // BT1: the sectors' shares and the interest on the idle cash are the portfolio's whole return.
  expect(screen.getByRole('row', { name: /^Interest on idle cash/ })).toHaveTextContent(
    'Interest on idle cash—1.00%—2.00% a year on the cash no allocation holds',
  );
  expect(screen.getByRole('row', { name: /^All sectors/ })).toHaveTextContent('5.00%');
  expect(screen.getByRole('cell', { name: 'TA35 7.00%' })).toBeVisible();
  expect(screen.getByText(/buy-and-hold of TA35 from .* until TA35's first bar/)).toBeVisible();
});
