import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { MarketGroup, StockRow } from '../api/markets.ts';
import { Movers } from './Movers.tsx';

const row = (symbol: string, change: number, over: Partial<StockRow> = {}): StockRow => ({
  symbol,
  display: symbol,
  name: `${symbol} Inc.`,
  time: '2026-11-24',
  session: '2026-11-24',
  last: 100,
  previous: 100,
  change,
  live: false,
  returns: { '1W': change * 2 },
  sector: 'Information Technology',
  volumeRatio: 1,
  ...over,
});

const groups = (members: StockRow[]): MarketGroup[] => [
  { name: 'Information Technology', market: 'US', benchmark: null, members },
  { name: 'Tel Aviv 35', market: 'Tel Aviv', benchmark: null, members: [row('TEVA.TA', 0.01)] },
];

const shown = () =>
  within(screen.getByRole('table'))
    .getAllByRole('rowheader')
    .map((cell) => cell.textContent);

describe('Movers', () => {
  it('ranks the day of the live trades, and says how many stocks it is of', () => {
    const live = { session: '2026-11-25', live: true };
    render(
      <Movers
        groups={groups([row('AAPL', 0.01, live), row('NVDA', 0.03, live), row('MSFT', 0.05)])}
        period="1D"
        onChart={vi.fn()}
      />,
    );
    // MSFT has not traded on the new session: its +5% is yesterday's, not set against today's.
    expect(shown()).toEqual(['NVDA', 'AAPL']);
    expect(screen.getByText(/of the 2 of 3 stocks priced on that day/)).toBeInTheDocument();
  });

  it('says a running session’s volume is so far, and charts a symbol', async () => {
    const user = userEvent.setup();
    const onChart = vi.fn();
    render(
      <Movers
        groups={groups([
          row('AAPL', 0.01, { live: true, volumeRatio: 0.4 }),
          row('NVDA', 0.03, { volumeRatio: 0.9 }),
          row('MSFT', -0.02, { volumeRatio: null }),
        ])}
        period="1D"
        onChart={onChart}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Volume' }));
    expect(shown()).toEqual(['NVDA', 'AAPL']);
    expect(screen.getByText(/The volume of 24\/11\/2026 so far/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'NVDA' }));
    expect(onChart).toHaveBeenCalledWith('NVDA');
  });

  it('follows the period, and ranks each market on its own', async () => {
    const user = userEvent.setup();
    render(
      <Movers
        groups={groups([row('AAPL', -0.01), row('NVDA', -0.03)])}
        period="1W"
        onChart={vi.fn()}
      />,
    );
    expect(screen.getByText('No stock rose over 1W.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Down' }));
    expect(shown()).toEqual(['NVDA', 'AAPL']);
    await user.click(screen.getByRole('button', { name: 'Tel Aviv' }));
    await user.click(screen.getByRole('button', { name: 'Up' }));
    expect(shown()).toEqual(['TEVA.TA']);
  });
});
