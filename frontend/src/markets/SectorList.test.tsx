import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { MarketGroup, StockRow } from '../api/markets.ts';
import { SectorList } from './SectorList.tsx';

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
  returns: { '1W': -change },
  sector: '',
  volumeRatio: 1,
  spark: [],
  ...over,
});
const GROUPS: MarketGroup[] = [
  {
    name: 'Energy',
    market: 'US',
    benchmark: row('XLE', -0.01),
    members: [row('XOM', -0.02), row('CVX', 0.01), row('OLD', 0.09, { session: '2026-11-23' })],
  },
  { name: 'Utilities', market: 'US', benchmark: row('XLU', 0.02), members: [row('NEE', 0.02)] },
  { name: 'Tel Aviv 35', market: 'Tel Aviv', benchmark: null, members: [row('TEVA.TA', 0.01)] },
  { name: 'Empty', market: 'US', benchmark: null, members: [] },
];

it('lists the sectors and the stocks of one, the best first, and charts a stock (PH3)', async () => {
  const onChart = vi.fn();
  const onPeriod = vi.fn();
  const list = (period: string) => (
    <SectorList
      groups={GROUPS}
      periods={['1D', '1W']}
      period={period}
      onPeriod={onPeriod}
      onChart={onChart}
    />
  );
  const { rerender } = render(list('1D'));
  const names = () =>
    screen.getAllByRole('listitem').map((li) => li.querySelector('summary')?.textContent);
  expect(names()).toEqual(['Utilities+2.00%', 'Energy−1.00%', 'Tel Aviv 35—']);
  const energy = screen.getAllByRole('listitem')[1] as HTMLElement;
  await userEvent.click(within(energy).getByText('Energy'));
  // OLD's change is of the session before: not set against the day's.
  expect(
    within(energy)
      .getAllByRole('button')
      .map((b) => b.textContent),
  ).toEqual(['CVXCVX Inc.+1.00%', 'XOMXOM Inc.−2.00%', 'OLDOLD Inc.—']);
  await userEvent.click(within(energy).getByRole('button', { name: /^XOM/ }));
  expect(onChart).toHaveBeenCalledWith('XOM');
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Period' }), '1W');
  expect(onPeriod).toHaveBeenCalledWith('1W');
  rerender(list('1W'));
  expect(names()).toEqual(['Energy+1.00%', 'Utilities−2.00%', 'Tel Aviv 35—']);
});
