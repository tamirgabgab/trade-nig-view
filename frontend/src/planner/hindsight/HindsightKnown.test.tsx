import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { HindsightKnown as Known, HindsightList } from '../../api/hindsight.ts';
import {
  DEFAULT_HINDSIGHT,
  MOST_STOCKS,
  readHindsight,
  toHindsight,
  useHindsightStore,
} from '../../store/hindsightStore.ts';
import { HINDSIGHT } from '../../test/hindsightBody.ts';
import { jobRoutes, renderWithQuery, stubApi } from '../../test/render.tsx';
import { HindsightKnown } from './HindsightKnown.tsx';
import { luckText } from './hindsightLuck.ts';
import { HindsightStocks } from './HindsightStocks.tsx';
import type { HindsightRun } from './hindsightRun.ts';

const RUN: HindsightRun = {
  request: { assets: [{ symbol: 'AAPL', weight: 1 }], end: null } as HindsightRun['request'],
  form: DEFAULT_HINDSIGHT,
  result: HINDSIGHT,
};
const left = (final: number) => ({ final, yearly: 0.1, yearly_real: 0.08 });
const next = (symbol: string, before: number, place: number) => ({
  symbol,
  before,
  after: 0.05,
  place,
});
const KNOWN: Known = {
  ceiling: left(400_000),
  ceiling_measured: 410_000,
  ways: [
    { key: 'winner', left: left(120_000), of_ceiling: 0.3, measured: 125_000, beats: 0.63 },
    { key: 'loser', left: left(60_000), of_ceiling: 0.15, measured: 60_000, beats: 0.2 },
    { key: 'even', left: left(100_000), of_ceiling: 0.25, measured: 100_000, beats: 0.5 },
  ],
  picks: [
    {
      date: '2021-03-01',
      early: true,
      winner: null,
      winner_change: null,
      loser: null,
      loser_change: null,
    },
    {
      date: '2022-01-03',
      early: false,
      winner: 'NVDA',
      winner_change: 1.25,
      loser: 'AAPL',
      loser_change: -0.1,
    },
    {
      date: '2023-01-03',
      early: false,
      winner: null,
      winner_change: null,
      loser: null,
      loser_change: null,
    },
  ],
  routes: {
    count: 10_000,
    every: false,
    low: 20_000,
    high: 300_000,
    quantiles: [30_000, 60_000, 100_000, 150_000, 250_000],
    edges: [20_000, 100_000, 300_000],
    counts: [5_000, 5_000],
  },
  repeat: {
    pairs: [
      {
        first: '2020-01-01',
        middle: '2021-01-01',
        last: '2022-01-01',
        stocks: 3,
        winner: next('NVDA', 1.2, 1),
        loser: next('AAPL', -0.2, 3),
      },
    ],
    winner: {
      firsts: 1,
      firsts_expected: 1 / 3,
      firsts_chance: 1 / 3,
      place: 0,
      place_chance: 1 / 3,
    },
    loser: { firsts: 0, firsts_expected: 1 / 3, firsts_chance: 1, place: 1, place_chance: 1 },
  },
  warnings: ['Nothing in the S&P 500 beside it: no prices before 2021-05-01'],
};
const LISTS: HindsightList[] = [
  {
    name: 'S&P 500',
    as_of: '2026-08-18',
    members: [
      { symbol: 'AAPL', name: 'Apple', kind: 'Information Technology' },
      { symbol: 'JPM', name: 'JPMorgan Chase', kind: 'Financials' },
      { symbol: 'BAC', name: 'Bank of America', kind: 'Financials' },
    ],
  },
  {
    name: 'ETFs in New York',
    as_of: null,
    members: [{ symbol: 'XLK', name: 'Technology fund', kind: 'Information Technology' }],
  },
];
const press = (name: string) => screen.getByRole('button', { name });
const cells = (table: string, name: string) =>
  within(
    within(screen.getByRole('table', { name: table }))
      .getByText(name)
      .closest('tr') as HTMLElement,
  )
    .getAllByRole('cell')
    .map((c) => c.textContent);

beforeEach(() => {
  useHindsightStore.setState({ form: DEFAULT_HINDSIGHT, colours: {} });
});

describe('HindsightKnown (MX7)', () => {
  const show = (answer: Known = KNOWN) => {
    const sent: unknown[] = [];
    stubApi(
      jobRoutes(
        '/api/planner/hindsight/known/job',
        '/api/planner/hindsight/known/jobs',
        answer,
        (init) => sent.push(JSON.parse(init?.body as string)),
      ),
    );
    renderWithQuery(<HindsightKnown run={RUN} />);
    return sent;
  };

  it('sets the ways that know nothing under the most, and asks again for another look-back', async () => {
    const user = userEvent.setup();
    const sent = show();
    await user.click(press('Run the ways that know nothing'));
    const table = 'Could it have been known';
    await screen.findByRole('table', { name: table });
    expect(sent).toEqual([
      { ...RUN.request, end: HINDSIGHT.end, lookback_months: 12, may_wait: true },
    ]);
    expect(cells(table, 'Knowing everything').slice(1, 3)).toEqual(['₪400,000.00', '100.00%']);
    expect(cells(table, 'The last winner')).toEqual([
      'The last winner', '₪120,000.00', '30.00%', '8.00%', '63.00% of the routes',
    ]); // prettier-ignore
    expect(
      screen.getByText(/On 1 of the 3 decisions no stock had prices so far back/),
    ).toBeVisible();
    expect(screen.getByText(/no prices before 01\/05\/2021/)).toBeVisible();
    // Each way is named on the graph of the random routes.
    const graph = screen.getByRole('img', { name: /^What the random routes left: 10,000 routes/ });
    for (const name of ['Knowing everything', 'The last winner', 'Equal split']) {
      expect(within(graph).getByText(name)).toBeInTheDocument();
    }
    // A line stands where the way is by the routes' own measure, not at its account's sum.
    const lineOf = (name: string) =>
      Number(
        within(graph).getByText(name).parentElement?.querySelector('line')?.getAttribute('x1'),
      );
    const [even, winner] = [lineOf('Equal split'), lineOf('The last winner')];
    const ratio = (winner - even) / (lineOf('Knowing everything') - even);
    expect(ratio).toBeCloseTo(Math.log(1.25) / Math.log(4.1), 6);
    // Why a rule held cash.
    const rules = screen.getByRole('table', { name: 'What the two rules bought' });
    expect(within(rules).getByText('No prices so far back')).toBeVisible();
    expect(within(rules).getByText('No stock rose')).toBeVisible();
    expect(cells('Does a winner go on winning', 'The winner').slice(1, 5)).toEqual([
      '1 of 1', '0.33', '33.33%', '100.00% of the others',
    ]); // prettier-ignore

    const months = screen.getByLabelText('Look back, months');
    await user.clear(months);
    await user.type(months, '6{Enter}');
    fireEvent.blur(months);
    await user.click(screen.getByLabelText('Money may wait in cash'));
    expect(screen.queryByRole('table', { name: table })).toBeNull();
    await user.click(press('Run the ways that know nothing'));
    await waitFor(() => {
      expect(sent[1]).toMatchObject({ lookback_months: 6, may_wait: false });
    });
    expect(await screen.findByText(/a stock on each decision/)).toBeVisible();
  });

  it('says when every route was run, and when no two periods can be compared', async () => {
    show({ ...KNOWN, repeat: null, routes: { ...KNOWN.routes, count: 256, every: true } });
    await userEvent.click(press('Run the ways that know nothing'));
    expect(await screen.findByText(/^All 256 routes there are/)).toBeVisible();
    expect(screen.getByText(/No two periods of 12 months have prices of two stocks/)).toBeVisible();
  });

  it('draws routes that were left with nothing on a plain axis', async () => {
    show({ ...KNOWN, routes: { ...KNOWN.routes, low: 0, edges: [0, 100_000, 300_000] } });
    await userEvent.click(press('Run the ways that know nothing'));
    expect(await screen.findByRole('img', { name: /from ₪0\.00 to/ })).toBeVisible();
  });

  it('is of the comparison and not of the run, and is read back within its range', () => {
    const form = { ...DEFAULT_HINDSIGHT, known: { months: 3, cash: false } };
    expect(toHindsight(form)).toEqual(toHindsight(DEFAULT_HINDSIGHT));
    expect(readHindsight(form).known).toEqual({ months: 3, cash: false });
    expect(readHindsight({ ...form, known: { months: 900, cash: 'x' } }).known).toEqual({
      months: 60,
      cash: true,
    });
    expect(readHindsight({ ...form, known: undefined }).known).toEqual(DEFAULT_HINDSIGHT.known);
  });

  it('speaks of a repeat only when chance would rarely have it', () => {
    const repeat = KNOWN.repeat as NonNullable<Known['repeat']>;
    expect(luckText(repeat)).toMatch(/^In this one pair of periods there is no sign/);
    const rare = { ...repeat, winner: { ...repeat.winner, place_chance: 0.01 } };
    expect(luckText(rare)).toMatch(/did better afterwards than chance would often have it/);
  });
});

describe('HindsightPicker (MX7)', () => {
  const stock = (symbol: string) => ({
    symbol,
    currency: 'USD' as const,
    dividendYield: 0,
    withheld: 0,
  });
  const symbols = () => useHindsightStore.getState().form.stocks.map((s) => s.symbol);
  const open = async () => {
    stubApi({ '/api/planner/hindsight/lists': { body: LISTS } });
    renderWithQuery(<HindsightStocks />);
    const user = userEvent.setup();
    await user.click(press('Pick from an index or ETFs'));
    await screen.findByRole('list', { name: 'The members of S&P 500' });
    return user;
  };

  it('ticks stocks by kind and name, and whole ETFs, into the plan’s own list', async () => {
    const user = await open();
    expect(screen.getByText(/The index as of 18\/08\/2026/)).toBeVisible();
    await user.click(screen.getByRole('checkbox', { name: /^AAPL/ }));
    await user.selectOptions(screen.getByLabelText('Kind'), 'Financials');
    expect(screen.queryByRole('checkbox', { name: /^AAPL/ })).toBeNull();
    await user.type(screen.getByLabelText('Find a name or a ticker'), 'bank');
    expect(screen.getAllByRole('checkbox')).toHaveLength(1);
    await user.clear(screen.getByLabelText('Find a name or a ticker'));
    await user.click(press('Add all shown'));
    expect(symbols()).toEqual(['AAPL', 'JPM', 'BAC']);
    expect(press('Add all shown')).toBeDisabled();
    // Another list has no such kind: all of it is shown.
    await user.selectOptions(screen.getByLabelText('From'), 'ETFs in New York');
    await user.click(screen.getByRole('checkbox', { name: /^XLK/ }));
    expect(symbols()).toEqual(['AAPL', 'JPM', 'BAC', 'XLK']);
    await user.click(screen.getByRole('checkbox', { name: /^XLK/ }));
    expect(symbols()).toEqual(['AAPL', 'JPM', 'BAC']);
    await user.click(press('Close the lists'));
    expect(screen.queryByLabelText('From')).toBeNull();
  });

  it('adds every stock of an index at once, with what that asks of the first run', async () => {
    const members = Array.from({ length: 503 }, (_, k) => ({
      symbol: k === 0 ? 'AAPL' : `S${String(k)}`,
      name: 'x',
      kind: 'Energy',
    }));
    const index = { name: 'S&P 500', as_of: '2026-08-18', members };
    stubApi({ '/api/planner/hindsight/lists': { body: [index, LISTS[1]] } });
    useHindsightStore.setState({
      form: { ...DEFAULT_HINDSIGHT, stocks: [{ ...stock('AAPL'), dividendYield: 2 }] },
    });
    renderWithQuery(<HindsightStocks />);
    const user = userEvent.setup();
    await screen.findByRole('option', { name: 'S&P 500 (503)' });
    // Whole ETFs are not an index: their groups are already in the list.
    expect(screen.queryByRole('option', { name: /ETFs in New York/ })).toBeNull();
    expect(screen.queryByText(/The first run of a day/)).toBeNull();
    await user.selectOptions(screen.getByLabelText('Add a whole list'), 'index:S&P 500');
    expect(symbols()).toHaveLength(503);
    // The one that was there stays as it was.
    expect(useHindsightStore.getState().form.stocks[0]?.dividendYield).toBe(2);
    expect(screen.getByText(/^503 of at most 600\./)).toBeVisible();
    expect(screen.getByText(/The first run of a day .* about 6 minutes/)).toBeVisible();
    await user.click(press('Clear the stocks'));
    expect(symbols()).toEqual([]);
  });

  it('does not run the plan on Enter in its search', async () => {
    const submit = vi.fn((event: { preventDefault: () => void }) => {
      event.preventDefault();
    });
    stubApi({ '/api/planner/hindsight/lists': { body: LISTS } });
    renderWithQuery(
      <form onSubmit={submit}>
        <HindsightStocks />
        <button type="submit">Run</button>
      </form>,
    );
    const user = userEvent.setup();
    await user.click(press('Pick from an index or ETFs'));
    await user.type(await screen.findByLabelText('Find a name or a ticker'), 'apple{Enter}');
    expect(submit).not.toHaveBeenCalled();
    expect(screen.getAllByRole('checkbox')).toHaveLength(1);
  });

  it('adds no more than the plan can hold', async () => {
    const many = Array.from({ length: MOST_STOCKS - 1 }, (_, k) => stock(`S${String(k)}`));
    useHindsightStore.setState({ form: { ...DEFAULT_HINDSIGHT, stocks: many } });
    const user = await open();
    expect(press('Add all shown')).toBeDisabled();
    await user.click(screen.getByRole('checkbox', { name: /^JPM/ }));
    expect(symbols()).toHaveLength(MOST_STOCKS);
    expect(screen.getByRole('checkbox', { name: /^AAPL/ })).toBeDisabled();
    expect(screen.getByRole('checkbox', { name: /^JPM/ })).toBeEnabled();
  });
});
