import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerStress } from '../api/ledger.ts';
import { HOME_RESULT, TAX_PRESETS } from '../test/plannerHomeBody.ts';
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

let fail = false;

/** The routes, with the queries asked and the writes sent. */
function stub(data = DATA) {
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
    '/api/ledger/stand-ins/QQQ': write,
    '/api/ledger/stand-ins/NEW': write,
    '/api/planner/scenarios': { body: { scenarios: [] } },
    '/api/planner/tax-presets': { body: TAX_PRESETS },
    '/api/planner/home': { body: HOME_RESULT },
  });
  return { asked, sent };
}

const table = (name: string) => within(screen.getByRole('table', { name }));

test('the episodes, with the reason of one not computed and what stood for each holding', async () => {
  const user = userEvent.setup();
  const { asked } = stub();
  renderWithQuery(<StressTab />);
  await screen.findByRole('table', { name: 'Past episodes' });
  expect(asked).toEqual(['?spy_pct=-20&together=true']); // SPY −20% at first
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
    expect(asked.at(-1)).toBe('?spy_pct=-20&usd_pct=-10&together=false');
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
  stub();
  renderWithQuery(<StressTab />);
  await user.selectOptions(
    await screen.findByRole('combobox', { name: 'Apartment' }),
    'The Planner’s Home tab',
  );
  // HOME_RESULT: 1,000,000 less 600,000 of mortgage, beside the portfolio's 1,000.
  await screen.findByRole('table', { name: 'Net worth after' });
  const after = table('Net worth after');
  expect(after.getByRole('row', { name: /^Today/ })).toHaveTextContent('₪401,000.00');
  // What the episode could not measure stays at its value: 1,000 − 0.4 × 900.
  expect(after.getByRole('row', { name: /^US 2007-09/ })).toHaveTextContent('₪640.00');
  expect(after.queryByRole('row', { name: /^US 1973-74/ })).toBeNull();
  const change = screen.getByRole('spinbutton', { name: 'Apartment’s change' });
  await user.clear(change);
  await user.type(change, '-10');
  expect(after.getByRole('row', { name: /^US 2007-09/ })).toHaveTextContent('₪300,640.00');
  expect(after.getByRole('row', { name: /^Today/ })).toHaveTextContent('₪401,000.00');
});

test('a portfolio with no security says so', async () => {
  stub({ ...DATA, holdings: [] });
  renderWithQuery(<StressTab />);
  expect(await screen.findByText(/No security held/)).toBeInTheDocument();
  expect(screen.queryByRole('table')).toBeNull();
});
