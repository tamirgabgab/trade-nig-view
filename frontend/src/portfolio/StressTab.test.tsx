import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerNetWorth, LedgerStress } from '../api/ledger.ts';
import { TAX_PRESETS } from '../test/plannerHomeBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { StressTab } from './StressTab.tsx';

const YOUNG = { symbol: 'QQQ', how: null, beta: null, first: '2021-01-04', last: '2026-12-22' };
const BEFORE = { symbol: 'SPY', how: 'beta', beta: 1.1, first: '1999-01-04', last: '2021-01-01' };
const DATA = {
  total: 1000,
  starts: '1999-01-04',
  episodes: [
    { id: 'us-1973', name: 'US 1973-74', start: '1972-12-31', end: '1974-09-30', played: null },
    {
      id: 'us-2007',
      name: 'US 2007-09',
      start: '2007-09-30',
      end: '2009-02-28',
      played: {
        covered: 900,
        change: -0.4,
        low: -0.5,
        low_day: '2008-11-20',
        stood_in: 450,
        lines: [
          { name: 'QQQ', value: 450, change: -0.6, stand_ins: [BEFORE] },
          { name: 'SPY', value: 450, change: -0.2, stand_ins: [] },
        ],
        missing: ['NEW'],
      },
    },
  ],
  period: null,
  shock: {
    covered: 900,
    spy: -0.2,
    dollar: 0.05,
    change: -0.15,
    lines: [{ name: 'QQQ', value: 450, change: -0.18, stand_ins: [] }],
  },
  worst: {
    covered: 900,
    spy: -0.2,
    dollar: 0.05,
    change: -0.16,
    lines: [{ name: 'QQQ', value: 450, change: -0.19, stand_ins: [] }],
  },
  reverse: {
    covered: 900,
    loss: 0.2,
    months: 5220,
    chance: 0.0193,
    deviations: 2.07,
    likeliest: { spy: -0.175, dollar: -0.014 },
    lines: [{ name: 'QQQ', value: 450, change: -0.4, stand_ins: [] }],
    spy_alone: -0.23,
    dollar_alone: null,
    happened: {
      since: '2000-01-01',
      starts: 6775,
      share: 0.052,
      times: 4,
      worst: -0.4836,
      worst_end: '2008-10-09',
    },
  },
  reverse_note: null,
  hedge: {
    name: '',
    value: 900,
    dollars: 0.9,
    none: 0.12,
    full: 0.14,
    best: 0,
    least: 0.12,
    dollar_share: -0.03,
  },
  hedges: [],
  months: 5220,
  holdings: [
    {
      symbol: 'QQQ',
      name: 'Nasdaq 100',
      value: 450,
      parts: [YOUNG, BEFORE],
      chosen: null,
      suggested: { symbol: 'SPY', how: 'beta' },
    },
    {
      symbol: 'NEW',
      name: null,
      value: 100,
      parts: [{ ...YOUNG, symbol: 'NEW', first: '2026-06-01' }],
      chosen: { symbol: 'XLK', how: 'asis' },
      suggested: { symbol: 'SPY', how: 'beta' },
    },
  ],
  excluded: [{ name: 'Pension', value: 50, reason: 'A fund with no basket' }],
  warnings: [],
} as unknown as LedgerStress;

const WORTH = {
  days: ['2026-01-16'],
  parts: [
    { group: 'portfolio', values: [1000] },
    { group: 'apartment', values: [1e6] },
    { group: 'mortgage', values: [-6e5] },
    { group: 'loans', values: [-200] },
  ],
  apartment: {
    bought: '2026-01-15',
    loan: 6.1e5,
    tracks: 1,
    value: 1e6,
    balance: 6e5,
    computed: 6e5,
    after_sale: 3.7e5,
  },
  mortgage: [],
  assets: [],
  loans: [],
  warnings: [],
} satisfies LedgerNetWorth;

/** What every request asks to reverse at first (RM6). */
const LOSS = '&loss=20&loss_unit=percent&over=year';

let fail = false;

/** The routes, with the queries asked and the writes sent. */
function stub(data = DATA, awards: unknown[] = [], worth: LedgerNetWorth = WORTH) {
  const asked: string[] = [];
  const sent: [string, string, unknown][] = [];
  const write = (url: URL, init?: RequestInit) => {
    const body: unknown = init?.body === undefined ? null : JSON.parse(init.body as string);
    sent.push([init?.method ?? 'GET', url.pathname, body]);
    return Promise.resolve(new Response(null, { status: 204 }));
  };
  stubApi({
    '/api/ledger/stress': (url) => {
      asked.push(url.search);
      if (fail) return Promise.resolve(jsonResponse({ detail: 'No rate' }, 422));
      return Promise.resolve(jsonResponse(data));
    },
    '/api/ledger/employer': { body: { awards } },
    '/api/ledger/stand-ins/QQQ': write,
    '/api/ledger/stand-ins/NEW': write,
    '/api/planner/scenarios': { body: { scenarios: [] } },
    '/api/planner/tax-presets': { body: TAX_PRESETS },
    '/api/ledger/net-worth': { body: worth },
  });
  return { asked, sent };
}

const table = (name: string) => within(screen.getByRole('table', { name }));

test('the episodes, with the reason of one not computed and what stood for each holding', async () => {
  const user = userEvent.setup();
  const { asked } = stub();
  renderWithQuery(<StressTab />);
  await screen.findByRole('table', { name: 'Past episodes' });
  expect(asked).toEqual([`?spy_pct=-20&together=true${LOSS}`]); // SPY −20% at first
  const episodes = table('Past episodes');
  expect(episodes.getByRole('row', { name: /^US 1973-74/ })).toHaveTextContent('Not computed');
  // Of the shekels measured: 900 of the 1,000.
  expect(episodes.getByRole('row', { name: /^US 2007-09/ })).toHaveTextContent(
    /−40\.00%−₪360\.00−50\.00%.*90\.00%50\.00%/,
  );
  expect(screen.queryByRole('table', { name: 'Holdings in US 2007-09' })).toBeNull();
  await user.click(screen.getByRole('button', { name: 'Each holding in US 2007-09' }));
  expect(table('Holdings in US 2007-09').getByRole('row', { name: /^QQQ/ })).toHaveTextContent(
    'SPY at a beta of 1.100',
  );
  expect(screen.getByText('No price then, left out: NEW.')).toBeInTheDocument();
  expect(screen.getByText(/Pension \(₪50\.00\): A fund with no basket/)).toBeInTheDocument();
});

test('a shock asks for what is typed, and says what it could not measure', async () => {
  const user = userEvent.setup();
  const { asked } = stub();
  renderWithQuery(<StressTab />);
  await screen.findByRole('table', { name: 'The month' });
  expect(table('The month').getAllByRole('row')).toHaveLength(3);
  expect(screen.getByText('Less than two years of prices, left out: NEW.')).toBeInTheDocument();
  await user.type(screen.getByRole('spinbutton', { name: 'Dollar moves' }), '-10');
  await user.click(screen.getByRole('checkbox', { name: /follows the other/ }));
  await waitFor(() => {
    expect(asked.at(-1)).toBe(`?spy_pct=-20&usd_pct=-10&together=false${LOSS}`);
  });
  // A failed answer keeps the last one on screen, with the fields.
  fail = true;
  await user.type(screen.getByRole('textbox', { name: 'Your period from' }), '01/01/2024{Enter}');
  await user.type(screen.getByRole('textbox', { name: 'Your period to' }), '30/06/2024{Enter}');
  expect(await screen.findByRole('alert')).toHaveTextContent('No rate');
  expect(asked.at(-1)).toContain('start=2024-01-01&end=2024-06-30');
  expect(screen.getByRole('table', { name: 'The month' })).toBeInTheDocument();
  fail = false;
  // A day after today is not taken.
  const to = screen.getByRole('textbox', { name: 'Your period to' });
  await user.clear(to);
  await user.type(to, '30/06/2999{Enter}');
  expect(to).toBeInvalid();
  const spy = screen.getByRole('spinbutton', { name: 'SPY moves' });
  await user.clear(spy);
  await user.type(spy, '-100');
  expect(spy).toBeInvalid();
  await waitFor(() => {
    expect(asked.at(-1)).toMatch(/^\?usd_pct=-10&together=false/);
  });
});

test('a stand-in is changed, and goes back to the suggestion', async () => {
  const user = userEvent.setup();
  const { sent } = stub();
  renderWithQuery(<StressTab />);
  await user.click(await screen.findByRole('button', { name: 'Change the stand-in of QQQ' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Stand-in of QQQ' }));
  const security = dialog.getByRole('textbox', { name: 'Security' });
  expect(security).toHaveValue('SPY');
  expect(dialog.queryByRole('button', { name: 'Use the suggestion' })).toBeNull();
  expect(dialog.getByRole('combobox', { name: 'How it is used' })).toHaveValue('beta');
  await user.clear(security);
  await user.type(security, 'XLK');
  await user.selectOptions(dialog.getByRole('combobox', { name: 'How it is used' }), 'asis');
  await user.click(dialog.getByRole('button', { name: 'Save stand-in' }));
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).toBeNull();
  });
  await user.click(screen.getByRole('button', { name: 'Change the stand-in of NEW' }));
  await user.click(screen.getByRole('button', { name: 'Use the suggestion' }));
  await waitFor(() => {
    expect(sent).toEqual([
      ['PUT', '/api/ledger/stand-ins/QQQ', { symbol: 'XLK', how: 'asis' }],
      ['DELETE', '/api/ledger/stand-ins/NEW', null],
    ]);
  });
});

test('net worth after each: the apartment moves by the typed percent alone', async () => {
  const user = userEvent.setup();
  stub(DATA, [], { ...WORTH, warnings: ['Boat: no rate, not counted'] });
  renderWithQuery(<StressTab />);
  await user.selectOptions(
    await screen.findByRole('combobox', { name: 'Apartment' }),
    'The Planner’s Apartment tab',
  );
  // What the net worth leaves out is said beside it (DH9).
  expect(await screen.findByText(/Boat: no rate, not counted/)).toBeVisible();
  // 1,000,000 less 600,000 of mortgage, beside the portfolio's 1,000 and a loan of 200 (DH4).
  await screen.findByRole('table', { name: 'Net worth after' });
  const after = table('Net worth after');
  expect(after.getByRole('row', { name: /^Today/ })).toHaveTextContent('₪400,800.00');
  expect(after.getByRole('columnheader', { name: 'Other assets less loans' })).toBeVisible();
  // What the episode could not measure stays at its value: 1,000 − 0.4 × 900.
  expect(after.getByRole('row', { name: /^US 2007-09/ })).toHaveTextContent('₪640.00');
  expect(after.queryByRole('row', { name: /^US 1973-74/ })).toBeNull();
  const change = screen.getByRole('spinbutton', { name: 'Apartment’s change' });
  await user.clear(change);
  await user.type(change, '-10');
  expect(after.getByRole('row', { name: /^US 2007-09/ })).toHaveTextContent('₪300,440.00');
  expect(after.getByRole('row', { name: /^Today/ })).toHaveTextContent('₪400,800.00');
});

test('with no asset or loan there is no column of them, whatever the amounts add up to', async () => {
  const user = userEvent.setup();
  const odd = [19_523.16, 2_687_832.76, -1_097_946.28];
  const parts = WORTH.parts.slice(0, 3).map((p, i) => ({ ...p, values: [odd[i] ?? 0] }));
  // What is left after taking the three off their sum is not 0.
  expect(
    odd.reduce(
      (a, b) => a - b,
      odd.reduce((a, b) => a + b, 0),
    ),
  ).not.toBe(0);
  stub(DATA, [], { ...WORTH, parts });
  renderWithQuery(<StressTab />);
  await user.selectOptions(
    await screen.findByRole('combobox', { name: 'Apartment' }),
    'The Planner’s Apartment tab',
  );
  await screen.findByRole('table', { name: 'Net worth after' });
  expect(screen.queryByRole('columnheader', { name: 'Other assets less loans' })).toBeNull();
});

test('a portfolio with no security says so', async () => {
  stub({ ...DATA, holdings: [] });
  renderWithQuery(<StressTab />);
  expect(await screen.findByText(/No security held/)).toBeInTheDocument();
  expect(screen.queryByRole('table')).toBeNull();
});

test('the likeliest way to lose an amount, in percent or in shekels', async () => {
  const user = userEvent.setup();
  const { asked } = stub();
  renderWithQuery(<StressTab />);
  const region = within(await screen.findByRole('region', { name: 'Losing an amount' }));
  expect(asked[0]).toContain('loss=20&loss_unit=percent&over=year');
  expect(region.getByText(/How likely/)).toHaveTextContent(
    'How likely: 1.93% by the formula (2.07 deviations from the average). Since',
  );
  expect(region.getByText(/How likely/)).toHaveTextContent(
    'lost as much or more over 5.20% of the years, 4 separate times; the worst was −48.36%',
  );
  expect(region.getByText(/far more often than the formula says/)).toBeVisible();
  const row = (name: RegExp) => table('What would lose it').getByRole('row', { name });
  expect(row(/The likeliest/)).toHaveTextContent('−17.50%−1.40%−20.00%−₪180.00');
  expect(row(/SPY alone/)).toHaveTextContent('−23.00%0.00%−20.00%');
  expect(row(/The dollar alone/)).toHaveTextContent('No move from −99% to +100% does it');
  expect(
    table('Each holding in the likeliest').getByRole('row', { name: /QQQ/ }),
  ).toHaveTextContent('₪450.00−40.00%−₪180.00');
  expect(region.getByText(/Of the ₪900\.00 measured, not of the ₪1,000\.00 held/)).toBeVisible();

  // The other unit shows what is typed, before its answer too; the length is asked for.
  await user.clear(region.getByRole('spinbutton', { name: /Lose/ }));
  await user.type(region.getByRole('spinbutton', { name: /Lose/ }), '30');
  await user.click(region.getByRole('radio', { name: '₪' }));
  expect(region.getByRole('spinbutton', { name: /Lose/ })).toHaveValue(270);
  await user.click(region.getByRole('radio', { name: 'A month' }));
  await waitFor(() => {
    expect(asked.at(-1)).toContain('loss=270&loss_unit=ils&over=month');
  });

  // A loss that cannot be is said, and nothing is shown for it.
  await user.clear(region.getByRole('spinbutton', { name: /Lose/ }));
  expect(region.getByText('More than 0')).toBeVisible();
  expect(region.queryByRole('table')).toBeNull();
});

test('a loss their own average makes needs no move (RM11)', async () => {
  if (DATA.reverse === null) throw new Error('no reverse');
  stub({ ...DATA, reverse: { ...DATA.reverse, spy_alone: 0, dollar_alone: 0 } });
  renderWithQuery(<StressTab />);
  await screen.findByRole('table', { name: 'What would lose it' });
  for (const name of [/SPY alone/, /The dollar alone/]) {
    expect(table('What would lose it').getByRole('row', { name })).toHaveTextContent(
      'No move is needed: at their own past average they lose it already',
    );
  }
});

test('why the reverse is not computed', async () => {
  stub({ ...DATA, reverse: null, reverse_note: 'More than everything that can fall is worth' });
  renderWithQuery(<StressTab />);
  expect(
    await screen.findByText('Not computed: More than everything that can fall is worth.'),
  ).toBeVisible();
});

test('the employer’s vested shares join on a tick, offered only when there are some (RM10)', async () => {
  const user = userEvent.setup();
  const { asked } = stub(DATA, [{}]);
  renderWithQuery(<StressTab />);
  await user.click(await screen.findByRole('checkbox', { name: 'With your employer’s shares' }));
  await waitFor(() => {
    expect(asked.at(-1)).toBe(`?spy_pct=-20&together=true${LOSS}&employer=true`);
  });
});
