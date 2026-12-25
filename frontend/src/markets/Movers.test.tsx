import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactElement } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { MarketGroup, StockRow } from '../api/markets.ts';
import { renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { Movers } from './Movers.tsx';

const clock = vi.hoisted(() => ({ now: new Date('2026-11-24T16:00:00Z') })); // 11:00 in New York
vi.mock('../components/useNow.ts', () => ({ useNow: () => clock.now }));

const render = (ui: ReactElement) => {
  stubApi({ '/api/symbols': { body: SYMBOLS } });
  return renderWithQuery(ui);
};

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
  spark: [],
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
  beforeEach(() => {
    clock.now = new Date('2026-11-24T16:00:00Z');
  });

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

  it('says the volume of a session still open is so far, and charts a symbol', async () => {
    const user = userEvent.setup();
    const onChart = vi.fn();
    const { unmount } = render(
      <Movers
        groups={groups([
          row('AAPL', 0.01, { volumeRatio: 0.4 }),
          row('NVDA', 0.03, { volumeRatio: 0.9 }),
          row('MSFT', -0.02, { volumeRatio: null }),
        ])}
        period="1D"
        onChart={onChart}
      />,
    );
    await user.click(screen.getByRole('radio', { name: 'Volume' }));
    expect(shown()).toEqual(['NVDA', 'AAPL']);
    expect(await screen.findByText(/The volume of 24\/11\/2026 so far/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'NVDA' }));
    expect(onChart).toHaveBeenCalledWith('NVDA');
    unmount();

    // After the close the day's volume is whole.
    clock.now = new Date('2026-11-24T22:00:00Z');
    render(<Movers groups={groups([row('AAPL', 0.01)])} period="1D" onChart={vi.fn()} />);
    await user.click(screen.getByRole('radio', { name: 'Volume' }));
    expect(await screen.findByText(/^The volume of 24\/11\/2026 over/)).toBeInTheDocument();
  });

  it('ranks the volume of the bars’ day, not of the live trades ahead of them', async () => {
    const user = userEvent.setup();
    clock.now = new Date('2026-11-25T16:00:00Z');
    const live = { session: '2026-11-25', live: true };
    render(
      <Movers
        groups={groups([row('AAPL', 0.01, live), row('NVDA', 0.03, live)])}
        period="1D"
        onChart={vi.fn()}
      />,
    );
    await user.click(screen.getByRole('radio', { name: 'Volume' }));
    // Yesterday's bars hold the whole day's volume: of their date, and not so far.
    expect(await screen.findByText(/^The volume of 24\/11\/2026 over/)).toBeInTheDocument();
  });

  it('draws the last 20 closes beside the symbol, which has its menu (FL1)', () => {
    render(
      <Movers
        groups={groups([row('AAPL', 0.01, { spark: [1, 2, 3] }), row('NVDA', 0.03)])}
        period="1D"
        onChart={vi.fn()}
      />,
    );
    expect(screen.getByRole('columnheader', { name: 'Last 20 days' })).toBeInTheDocument();
    const line = (name: string) => screen.getByRole('row', { name }).querySelector('polyline');
    expect(line('AAPL Select AAPL AAPL Inc. +1.00%')).not.toBeNull();
    expect(line('NVDA Select NVDA NVDA Inc. +3.00%')).toBeNull();
    expect(screen.getByRole('button', { name: 'NVDA' })).toHaveAttribute(
      'data-symbol-menu',
      'NVDA',
    );
  });

  it('says a market without daily bars is still downloading', () => {
    const none = row('AAPL', 0, { time: null, session: null, change: null });
    render(<Movers groups={groups([none])} period="1D" onChart={vi.fn()} />);
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    expect(
      screen.getByText('No US stock has its daily bars yet: they are downloading.'),
    ).toBeInTheDocument();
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
    await user.click(screen.getByRole('radio', { name: 'Down' }));
    expect(shown()).toEqual(['NVDA', 'AAPL']);
    await user.click(screen.getByRole('radio', { name: 'Tel Aviv' }));
    await user.click(screen.getByRole('radio', { name: 'Up' }));
    expect(shown()).toEqual(['TEVA.TA']);
  });
});
