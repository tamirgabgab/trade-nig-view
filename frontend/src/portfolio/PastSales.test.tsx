import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerAccount, LedgerSales } from '../api/ledger.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PastSales } from './PastSales.tsx';

const ACCOUNTS = [
  { id: 1, name: 'Broker' },
  { id: 2, name: 'Bank' },
] as unknown as LedgerAccount[];
const NONE = { n: 0, windows: 0, mean: null, low: null, high: null, told: false };
const DATA: LedgerSales = {
  index: 'SPY',
  sales: [
    {
      day: '2024-12-02',
      account_id: 2,
      symbol: 'BBB',
      amount: 500,
      into: [{ symbol: 'BBB', share: 1 }],
      back: true,
      fee: 0,
      tax: null,
      after: [
        { months: 1, sold: 0.1, into: 0.1, index: 0.02 },
        { months: 3, sold: null, into: null, index: null },
      ],
      sell_when: null,
      as_written: null,
    },
    {
      day: '2024-03-04',
      account_id: 1,
      symbol: 'AAA',
      amount: 1000,
      into: [{ symbol: 'CCC', share: 0.75 }],
      back: false,
      fee: 7,
      tax: -40,
      after: [
        { months: 1, sold: 0.05, into: 0.08, index: 0.01 },
        { months: 3, sold: 0.2, into: null, index: 0.3 },
      ],
      sell_when: null,
      as_written: null,
    },
  ],
  means: [
    {
      ...NONE,
      months: 1,
      against: 'into',
      n: 30,
      windows: 12,
      mean: 0.02,
      low: 0.01,
      high: 0.03,
      told: true,
    },
    { ...NONE, months: 1, against: 'index', n: 12, windows: 1, mean: -0.01 },
    { ...NONE, months: 3, against: 'into', n: 4, windows: 4 },
    { ...NONE, months: 3, against: 'index', n: 30, windows: 5, mean: 0.01, low: -0.02, high: 0.04 },
  ],
  min_sales: 10,
  habits: [
    {
      december: true,
      gains: 185,
      gains_sold: 39,
      losses: 199,
      losses_sold: 9,
      days: 43,
      picked: 36,
      expected: 20.125,
      chance: 0,
      verdict: 'gains',
    },
    {
      december: false,
      gains: 0,
      gains_sold: 0,
      losses: 0,
      losses_sold: 0,
      days: 0,
      picked: 0,
      expected: 0,
      chance: 1,
      verdict: 'few',
    },
  ],
  warnings: ['No close near a day of a comparison: ZZZ'],
};

function show(data: LedgerSales, account: number | null = null) {
  const asked: string[] = [];
  stubApi({
    '/api/ledger/sales': (url) => {
      asked.push(url.search);
      return Promise.resolve(jsonResponse(data));
    },
  });
  renderWithQuery(<PastSales account={account} accounts={ACCOUNTS} currency="ILS" index="SPY" />);
  return asked;
}

const cells = (row: HTMLElement) =>
  within(row)
    .getAllByRole('cell')
    .map((c) => c.textContent);

test('the averages: a range, one window with none, and too few sales', async () => {
  show(DATA);
  const table = await screen.findByRole('table', { name: 'The sales together' });
  const [, ...rows] = within(table).getAllByRole('row');
  expect(rows.map(cells)).toEqual([
    ['1 month', '2.00%', '1.00% to 3.00%', '30 (12 apart)', 'More than luck explains'],
    ['3 months', 'Not enough yet: 4 of 10 sales got there'],
    ['1 month', '−1.00%', 'None: they all overlap', '12 (1 apart)', 'Cannot be told from luck'],
    ['3 months', '1.00%', '−2.00% to 4.00%', '30 (5 apart)', 'Cannot be told from luck'],
  ]);
  expect(screen.getByText(/ZZZ/)).toBeVisible();
});

test('each sale: where its money went, what it cost, and the gaps with their legs', async () => {
  const asked = show(DATA);
  const table = await screen.findByRole('table', { name: 'Each sale' });
  const back = within(table).getByRole('row', { name: /BBB/ });
  expect(cells(back)).toEqual([
    'Bank',
    '₪500.00',
    'BBB 100.00% (bought back)',
    '₪0.00',
    '—',
    '0.00%',
    '—',
    '−8.00%',
    '—',
  ]);
  const sale = within(table).getByRole('row', { name: /AAA/ });
  expect(cells(sale)).toEqual([
    'Broker',
    '₪1,000.00',
    'CCC 75.00%, cash 25.00%',
    '₪7.00',
    '−₪40.00',
    '3.00%',
    '—',
    '−4.00%',
    '10.00%',
  ]);
  expect(within(sale).getByRole('cell', { name: '3.00%' })).toHaveAttribute(
    'title',
    'What you sold: 5.00%; what you bought: 8.00%',
  );
  expect(asked).toEqual(['?currency=ILS&index=SPY']);
});

test('gains sold more readily than losses, and without December not enough to tell', async () => {
  show(DATA);
  const table = await screen.findByRole('table', { name: 'Gains and losses sold' });
  expect(cells(within(table).getByRole('row', { name: /^All/ }))).toEqual([
    '39 of 185 (21.08%)',
    '9 of 199 (4.52%)',
    '43',
    '36',
    '20.13',
    '0.00%',
    'Gains are sold more readily',
  ]);
  expect(cells(within(table).getByRole('row', { name: /^Without December/ }))).toEqual([
    '0 of 0',
    '0 of 0',
    '0',
    '0',
    '0.00',
    '100.00%',
    'Not enough yet to tell',
  ]);
});

test('no sale: said, with no table; an account asks for its own', async () => {
  const asked = show({ ...DATA, sales: [], means: [], habits: [], warnings: [] }, 2);
  expect(await screen.findByText('No sale in the ledger yet.')).toBeVisible();
  expect(screen.queryByRole('table')).toBeNull();
  expect(asked).toEqual(['?account_id=2&currency=ILS&index=SPY']);
});

test('a sale of a symbol with a thesis is asked whether it was for the reason written', async () => {
  const user = userEvent.setup();
  const [bbb, aaa] = DATA.sales as [LedgerSales['sales'][number], LedgerSales['sales'][number]];
  const sent: unknown[] = [];
  let yes = false;
  const sales = () => [
    { ...bbb, sell_when: '' },
    { ...aaa, sell_when: 'Dear', as_written: yes || null },
  ];
  stubApi({
    '/api/ledger/sales': () => jsonResponse({ ...DATA, sales: sales() }),
    '/api/ledger/answers': (_, init) => {
      sent.push(JSON.parse(init?.body as string));
      yes = true;
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
  renderWithQuery(<PastSales account={null} accounts={ACCOUNTS} currency="ILS" index="SPY" />);
  expect(await screen.findByText(/reason you had written: 0 yes, 0 no, 1 not/)).toBeVisible();
  const [asked, ...others] = screen.getAllByRole('combobox');
  expect(others).toEqual([]); // a thesis that does not say what would make the user sell
  expect(asked).toHaveAccessibleName('For the reason you wrote: AAA, 04/03/2024');
  await user.selectOptions(asked as HTMLElement, 'Yes');
  expect(await screen.findByText(/1 yes, 0 no, 0 not answered/)).toBeVisible();
  // The reason of a broken rule is not in it: it stays as it was saved.
  expect(sent).toEqual([
    { account_id: 1, day: '2024-03-04', symbol: 'AAA', side: 'sell', as_written: true },
  ]);
});

test('an answer that was not saved says so (RM9)', async () => {
  const user = userEvent.setup();
  const sale = { ...DATA.sales[0], sell_when: 'Dear', as_written: null };
  stubApi({
    '/api/ledger/sales': () => jsonResponse({ ...DATA, sales: [sale] }),
    '/api/ledger/answers': () => jsonResponse({ detail: 'The database is locked' }, 500),
  });
  renderWithQuery(<PastSales account={null} accounts={ACCOUNTS} currency="ILS" index="SPY" />);
  await user.selectOptions(await screen.findByRole('combobox'), 'Yes');
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('The database is locked');
  });
  expect(screen.getByRole('combobox')).toHaveDisplayValue('Not answered');
});

test('on the phone the answer is read, not given (PH3)', async () => {
  localStorage.setItem('chartlab.phone', '1');
  show({ ...DATA, sales: DATA.sales.map((s) => ({ ...s, sell_when: 'Dear', as_written: true })) });
  const answer = await screen.findByRole('combobox', { name: /^For the reason you wrote: AAA/ });
  expect(answer).toBeDisabled();
  expect(answer).toHaveDisplayValue('Yes');
  localStorage.clear();
});
