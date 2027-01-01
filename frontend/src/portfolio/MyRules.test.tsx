import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerAccount, LedgerRules } from '../api/ledger.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { MyRules } from './MyRules.tsx';
import { brokeText } from './rulesView.ts';

type Rule = LedgerRules['rules'][number];
type Cost = Rule['since']['costs'][number];

const ACCOUNTS = [
  { id: 1, name: 'Broker' },
  { id: 2, name: 'Bank' },
] as unknown as LedgerAccount[];
const NONE = { kept: 0, broke: 0, unread: 0, over: null, costs: [] };
const cost = (months: number, more: Partial<Cost> = {}): Cost => ({
  months,
  kept: 12,
  broke: 4,
  kept_mean: null,
  broke_mean: null,
  gap: null,
  low: null,
  high: null,
  told: false,
  ...more,
});
const WEIGHT: Rule = {
  rule: 'weight',
  value: 20,
  changed: '2026-06-01',
  first: 20,
  least: 1,
  most: 100,
  since: { ...NONE, kept: 12, broke: 4, unread: 1, costs: [cost(1), cost(12)] },
  before: {
    ...NONE,
    kept: 30,
    broke: 11,
    costs: [
      cost(1, { broke: 11, kept_mean: 0.02, broke_mean: -0.03, gap: -0.05 }),
      cost(12, {
        kept: 30,
        broke: 11,
        kept_mean: 0.02,
        broke_mean: -0.08,
        gap: -0.1,
        low: -0.18,
        high: -0.02,
        told: true,
      }),
    ],
  },
};
const FEE: Rule = {
  ...WEIGHT,
  rule: 'fee',
  value: null,
  changed: null,
  first: 0.5,
  least: 0,
  since: NONE,
  before: NONE,
};
const DATA: LedgerRules = {
  index: 'SPY',
  rules: [WEIGHT, FEE],
  breaches: [
    {
      account_id: 1,
      day: '2026-07-08',
      symbol: 'AAA',
      side: 'buy',
      broken: [{ rule: 'weight', number: 31.5, limit: 20, since: true }],
      reason: 'Sure of it',
    },
    {
      account_id: 2,
      day: '2024-03-05',
      symbol: 'BBB',
      side: 'sell',
      broken: [{ rule: 'held', number: 1, limit: 90, since: false }],
      reason: '',
    },
  ],
  min_trades: 10,
  warnings: ['No close near a day of a comparison: ZZZ'],
};

let sent: { path: string; body: unknown }[] = [];

/** What an answer waits for before it is saved. */
let answered = Promise.resolve();

function show(data: LedgerRules) {
  sent = [];
  let now = data;
  const put = (next?: LedgerRules) => (url: URL, init?: RequestInit) => {
    sent.push({ path: url.pathname, body: JSON.parse(init?.body as string) });
    if (next !== undefined) now = next;
    return Promise.resolve(new Response(null, { status: 204 }));
  };
  const on = { ...FEE, value: 0.5, changed: '2026-12-23', since: { ...NONE, over: 12.5 } };
  stubApi({
    '/api/ledger/rules': (url) =>
      url.search === '?currency=ILS&index=SPY' ? jsonResponse(now) : jsonResponse({}, 500),
    '/api/ledger/rules/fee': put({ ...data, rules: [WEIGHT, on] }),
    '/api/ledger/rules/weight': put(),
    '/api/ledger/answers': (url, init) =>
      put()(url, init).then(async (r) => {
        await answered;
        return r;
      }),
  });
  renderWithQuery(<MyRules accounts={ACCOUNTS} currency="ILS" index="SPY" />);
}

const cells = (row: HTMLElement) =>
  within(row)
    .getAllByRole('cell')
    .map((c) => c.textContent);

test('each rule with its limit and the trades since it and before it', async () => {
  show(DATA);
  const table = await screen.findByRole('table', { name: 'My rules' });
  const weight = within(table).getByRole('row', { name: /Largest share/ });
  expect(within(weight).getByRole('checkbox')).toBeChecked();
  expect(within(weight).getByRole('spinbutton', { name: /^Limit: Largest share/ })).toHaveValue(20);
  expect(cells(weight).slice(1)).toEqual(['01/06/2026', '12', '4', '1', '30', '11', '0']);
  const fee = within(table).getByRole('row', { name: /Largest commission/ });
  expect(within(fee).getByRole('checkbox')).not.toBeChecked();
  expect(cells(fee)).toEqual(['Off (0.50%)', '—', '—', '—', '—', '—', '—', '—']);
  expect(screen.getByText(/ZZZ/)).toBeVisible();
});

test('what breaking it cost: too few since the rule, a range before it', async () => {
  const user = userEvent.setup();
  show(DATA);
  const table = await screen.findByRole('table', { name: 'What breaking a rule cost' });
  const row = () => within(table).getAllByRole('row')[1] as HTMLElement;
  expect(within(table).getAllByRole('row')).toHaveLength(2); // the rule that is off has none
  expect(cells(row())).toEqual(['Not enough yet: 12 kept and 4 broken got there, of 10 each']);
  await user.click(screen.getByRole('radio', { name: 'Before it' }));
  expect(cells(row())).toEqual([
    '2.00% (30)',
    '−8.00% (11)',
    '−10.00%',
    '−18.00% to −2.00%',
    'More than luck explains',
  ]);
  expect(screen.getByText(/chosen after seeing these trades/)).toBeVisible();
  await user.click(screen.getByRole('radio', { name: '1 month' }));
  expect(cells(row())[3]).toBe('None: they all overlap');
  expect(cells(row())[4]).toBe('Cannot be told from luck');
});

test('a trade that broke a rule, and why, written later', async () => {
  const user = userEvent.setup();
  show(DATA);
  const table = await screen.findByRole('table', { name: 'Trades that broke a rule' });
  const [, buy, ...none] = within(table).getAllByRole('row');
  expect(none).toEqual([]);
  expect(buy).toHaveTextContent(
    'Buy of AAA, 08/07/2026Broker31.50% of the portfolio after the buy (at most 20.00%)',
  );
  const why = within(buy as HTMLElement).getByRole('textbox');
  expect(why).toHaveValue('Sure of it');
  await user.click(why);
  await user.tab();
  expect(sent).toEqual([]); // left as it was
  await user.click(screen.getByRole('radio', { name: 'Before it' }));
  const sale = screen.getByRole('textbox', { name: 'Why: Sale of BBB, 05/03/2024' });
  await user.type(sale, 'Needed the money');
  await user.tab();
  await waitFor(() => {
    expect(sent).toEqual([
      {
        path: '/api/ledger/answers',
        body: {
          account_id: 2,
          day: '2024-03-05',
          symbol: 'BBB',
          side: 'sell',
          reason: 'Needed the money',
        },
      },
    ]);
  });
});

test('what is typed while a reason is being saved is not lost', async () => {
  const user = userEvent.setup();
  let saved = () => {};
  answered = new Promise((done) => {
    saved = done;
  });
  show(DATA);
  const why = await screen.findByRole('textbox', { name: /^Why: Buy of AAA/ });
  await user.type(why, ', and');
  await user.tab();
  await user.type(why, ' more');
  await act(async () => {
    saved();
    await answered;
  });
  await waitFor(() => {
    expect(why).toHaveValue('Sure of it, and more');
  });
  await user.tab();
  await waitFor(() => {
    expect(sent.map((s) => (s.body as { reason: string }).reason)).toEqual([
      'Sure of it, and',
      'Sure of it, and more',
    ]);
  });
  answered = Promise.resolve();
});

test('a rule is switched on at the limit offered, changed and switched off', async () => {
  const user = userEvent.setup();
  show(DATA);
  await user.click(
    await screen.findByRole('checkbox', { name: 'Largest commission, of the trade' }),
  );
  const costs = screen.getByRole('table', { name: 'What breaking a rule cost' });
  expect(await within(costs).findByText('₪12.50 of commissions above the limit')).toBeVisible();
  const limit = screen.getByRole('spinbutton', { name: /^Limit: Largest share/ });
  await user.clear(limit);
  await user.type(limit, '25{Enter}');
  await user.click(screen.getByRole('checkbox', { name: /Largest share/ }));
  await waitFor(() => {
    expect(sent).toEqual([
      { path: '/api/ledger/rules/fee', body: { value: 0.5 } },
      { path: '/api/ledger/rules/weight', body: { value: 25 } },
      { path: '/api/ledger/rules/weight', body: { value: null } },
    ]);
  });
});

test('every rule off: the switches and nothing more', async () => {
  show({ ...DATA, rules: [FEE], breaches: [], warnings: [] });
  expect(await screen.findByRole('table', { name: 'My rules' })).toBeVisible();
  expect(screen.getAllByRole('table')).toHaveLength(1);
});

test('what broke each rule, in words', () => {
  const said = (rule: Rule['rule'], number: number, limit: number) =>
    brokeText({ rule, number, limit });
  expect([
    said('pace', 4, 3),
    said('held', 1, 90),
    said('back', 12, 30),
    said('thesis', 1, 0),
    said('fee', 2, 0.5),
    said('rise', 25, 20),
    said('fall', 12, 10),
  ]).toEqual([
    'Buy number 4 of its month (at most 3)',
    'Held 1 day (at least 90)',
    'Bought back after 12 days (more than 30)',
    'No thesis by the day of the buy',
    'Commission of 2.00% of the trade (at most 0.50%)',
    'Up 25.00% in the month before (at most 20.00%)',
    'SPY fell 12.00% in the month before (at most 10.00%)',
  ]);
});

test('on the phone the rules and the reasons are read, not set (PH3)', async () => {
  localStorage.setItem('chartlab.phone', '1');
  show(DATA);
  const table = await screen.findByRole('table', { name: 'My rules' });
  for (const box of within(table).getAllByRole('checkbox')) expect(box).toBeDisabled();
  expect(cells(within(table).getByRole('row', { name: /Largest share/ }))[0]).toBe('20.00%');
  expect(screen.getByText('Sure of it')).toBeVisible();
  expect(screen.queryByRole('spinbutton')).toBeNull();
  expect(screen.queryByRole('textbox')).toBeNull();
  localStorage.clear();
});
