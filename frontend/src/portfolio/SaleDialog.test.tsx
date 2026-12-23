import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerSaleIn } from '../api/ledger.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { SaleDialog } from './SaleDialog.tsx';

const HOLDING = {
  symbol: 'AAPL',
  name: null,
  has_bars: true,
  chart_symbol: 'AAPL',
  model: false,
  currency: 'USD',
  cost: 1000,
  average_cost: 100,
  cost_ils: 3500,
  average_cost_ils: 350,
  lots: [],
};
const ACCOUNTS = [
  { id: 1, name: 'Bank', currency: 'ILS', kind: 'brokerage' },
  { id: 2, name: 'IRA', currency: 'ILS', kind: 'brokerage' },
];
const YEAR = {
  year: 2026,
  tax: 300,
  gains: 250,
  dividends: 0,
  surtax: 50,
  net: 6690,
  carried_out: 0,
  at_risk: 0,
  tax_without: 300,
};
/** The backend's answer: 10 units, January 100 shekels dearer for the test. */
const answer = (body: LedgerSaleIn) => ({
  account_id: body.account_id,
  symbol: 'AAPL',
  currency: 'USD',
  held: 10,
  units: body.units ?? 7,
  price: body.price ?? 200,
  price_day: body.price == null ? '2026-12-21' : null,
  gross: 2000,
  fee: 3,
  gross_ils: 7000,
  fee_ils: 10,
  exempt: body.account_id === 2,
  short: (body.net ?? 0) > 6690 ? (body.net ?? 0) - 6690 : 0,
  lots: [{ buy_day: '2025-01-02', units: 7, proceeds: 1990, cost: 1000, taxable: 1000 }],
  now: YEAR,
  january: { ...YEAR, year: 2027, tax: 400, gains: 350, net: 6590 },
  others:
    body.net == null
      ? []
      : ['AAPL', 'TEVA.TA'].map((symbol) => ({
          account_id: 1,
          symbol,
          units: 7,
          fee_ils: 10,
          tax: symbol === 'AAPL' ? 300 : -200,
          net: symbol === 'AAPL' ? 6690 : 990,
          short: symbol === 'AAPL' ? 0 : 10,
        })),
  bought_back: 'mark',
  bought_back_days: 7,
  late: false,
  not_modelled: ['A foreign tax credit'],
  warnings: [],
});

let asked: LedgerSaleIn[] = [];

beforeEach(() => {
  asked = [];
  stubApi({
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/ledger/holdings': {
      body: {
        holdings: [
          { ...HOLDING, account_id: 3, units: 50, model: true }, // nothing real to sell
          { ...HOLDING, account_id: 1, units: 10 },
          { ...HOLDING, account_id: 2, units: 4 },
          { ...HOLDING, account_id: 1, symbol: 'MSFT', chart_symbol: 'MSFT', units: 99 },
        ],
        cash: [],
        balances: [],
        warnings: [],
      },
    },
    '/api/ledger/sale': (_url, init) => {
      const body = JSON.parse(init?.body as string) as LedgerSaleIn;
      asked.push(body);
      return Promise.resolve(jsonResponse(answer(body)));
    },
  });
});

afterEach(() => {
  useUiStore.setState({ modal: null, sale: null });
  vi.unstubAllGlobals();
});

const open = (row?: string) => {
  useUiStore.getState().openSale({ symbol: 'AAPL', ...(row === undefined ? {} : { row }) });
  renderWithQuery(<SaleDialog />);
};

test('the whole holding at the last close at once, this year beside January (RM1)', async () => {
  open('1-AAPL');
  const stays = within(await screen.findByRole('table', { name: 'What stays' }));
  expect(asked).toEqual([{ account_id: 1, symbol: 'AAPL', units: 10, price: null }]);
  const row = (name: RegExp) =>
    within(stays.getByRole('row', { name }))
      .getAllByRole('cell')
      .map((c) => c.textContent);
  expect(stays.getByRole('columnheader', { name: 'Today (2026)' })).toBeInTheDocument();
  expect(row(/^Tax it adds/)).toEqual(['₪300.00', '₪400.00']);
  expect(row(/^Of it, the surtax/)).toEqual(['₪50.00', '₪50.00']);
  expect(stays.queryByRole('row', { name: /dividend tax/ })).toBeNull(); // 0 in both
  expect(row(/^What stays/)).toEqual(['₪6,690.00', '₪6,590.00']);
  expect(screen.getByText(/In January the same sale leaves ₪100.00 less/)).toBeInTheDocument();
  expect(screen.getByLabelText('The sale')).toHaveTextContent('the close of 2026-12-21');
  expect(screen.queryByRole('table', { name: /The same money/ })).toBeNull();
});

test('money needed asks for a net amount and lists every holding, neutrally (RM1)', async () => {
  const user = userEvent.setup();
  open('1-AAPL');
  await user.click(screen.getByRole('radio', { name: 'Money I need' }));
  expect(screen.getByText('Type the amount above 0.')).toBeInTheDocument();
  await user.type(screen.getByLabelText('Needed after the fee and the tax (₪)'), '7000');
  await user.type(screen.getByLabelText(/^Price \(\$/), '210.5');
  const others = within(
    await screen.findByRole('table', { name: 'The same money from each holding' }),
  );
  await waitFor(() => {
    expect(asked.at(-1)).toEqual({ account_id: 1, symbol: 'AAPL', net: 7000, price: 210.5 });
  });
  expect(others.getByRole('row', { name: /TEVA\.TA/ })).toHaveTextContent('saves ₪200.00');
  expect(others.getByRole('row', { name: /TEVA\.TA/ })).toHaveTextContent('₪990.00 (₪10.00 short)');
  expect(
    await screen.findByText(/Selling all of it leaves ₪6,690.00: ₪310.00 short/),
  ).toBeVisible();
  expect(screen.getByText(/a list to read, not a recommendation/)).toBeInTheDocument();
});

test('from the chart, the first account that holds it, and another by choice (RM1)', async () => {
  const user = userEvent.setup();
  open();
  const account = await screen.findByRole('combobox', { name: 'Account' });
  expect(
    within(account)
      .getAllByRole('option')
      .map((o) => o.textContent),
  ).toEqual(['Bank (10 units)', 'IRA (4 units)']);
  await user.type(screen.getByRole('textbox', { name: /^Price/ }), '150');
  await waitFor(() => {
    expect(asked.at(-1)).toMatchObject({ account_id: 1, price: 150 });
  });
  await user.selectOptions(account, 'IRA (4 units)');
  await waitFor(() => {
    // Not the price typed for the other account, which may be in the other currency (RM11).
    expect(asked.at(-1)).toMatchObject({ account_id: 2, units: 4, price: null });
  });
  expect(await screen.findByText(/pays no capital-gains tax/)).toBeInTheDocument();
});

test('a loss bought back says the tax if it is refused, or that it is not counted (RM2)', async () => {
  const loss = { ...YEAR, tax: -300, gains: -300, surtax: null, at_risk: 600, tax_without: -150 };
  const lots = [{ buy_day: '2025-01-02', units: 10, proceeds: 800, cost: 2000, taxable: -1200 }];
  let rule = 'mark';
  stubApi({
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/ledger/holdings': {
      body: { holdings: [{ ...HOLDING, account_id: 1, units: 10 }], cash: [], balances: [] },
    },
    '/api/ledger/sale': (_url, init) => {
      const sale = answer(JSON.parse(init?.body as string) as LedgerSaleIn);
      const now = { now: loss, january: { ...loss, year: 2027 }, lots };
      return Promise.resolve(jsonResponse({ ...sale, ...now, bought_back: rule, late: true }));
    },
  });
  useUiStore.getState().openSale({ symbol: 'AAPL' });
  const { unmount } = renderWithQuery(<SaleDialog />);
  const stays = within(await screen.findByRole('table', { name: 'What stays' }));
  expect(
    stays.getByRole('row', { name: /^Loss at risk: bought again within 7 days/ }),
  ).toHaveTextContent('₪600.00');
  expect(
    stays.getByRole('row', { name: /^Tax it adds if that loss is refused/ }),
  ).toHaveTextContent('saves ₪150.00');
  expect(screen.getByText(/Buying AAPL again/)).toHaveTextContent(
    'within 7 days of the sale puts its loss at risk too. A sale today may settle only in January',
  );
  unmount();
  rule = 'exclude';
  renderWithQuery(<SaleDialog />);
  const strict = within(await screen.findByRole('table', { name: 'What stays' }));
  expect(strict.getByRole('row', { name: /^Loss not counted: bought again/ })).toBeVisible();
  expect(strict.queryByRole('row', { name: /if that loss is refused/ })).toBeNull();
});

test('a tax that is not known shows neither a tax nor what stays (RM1)', async () => {
  const none = {
    ...answer({ account_id: 1, symbol: 'AAPL', units: 10 }),
    now: null,
    january: null,
  };
  stubApi({
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/ledger/holdings': {
      body: {
        holdings: [{ ...HOLDING, account_id: 1, units: 10 }],
        cash: [],
        balances: [],
        warnings: [],
      },
    },
    '/api/ledger/sale': { body: { ...none, warnings: ['AAPL: a lot has no shekel cost'] } },
  });
  open('1-AAPL');
  expect(await screen.findByText(/The tax is not known/)).toHaveTextContent('Proceeds ₪7,000.00');
  expect(screen.getByText('AAPL: a lot has no shekel cost')).toBeVisible();
  expect(screen.queryByRole('table', { name: 'What stays' })).toBeNull();
});

test('a refusal says why, and nothing is asked for an empty amount (RM1)', async () => {
  const user = userEvent.setup();
  stubApi({
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/ledger/holdings': {
      body: {
        holdings: [{ ...HOLDING, account_id: 1, units: 10 }],
        cash: [],
        balances: [],
        warnings: [],
      },
    },
    '/api/ledger/sale': () =>
      Promise.resolve(jsonResponse({ detail: 'No price of AAPL: type one' }, 422)),
  });
  useUiStore.getState().openSale({ symbol: 'AAPL', row: '1-AAPL' });
  // The app's own client, which asks a failed request again for seconds: a refusal is said at once.
  render(
    <QueryClientProvider client={new QueryClient()}>
      <SaleDialog />
    </QueryClientProvider>,
  );
  expect(await screen.findByRole('alert')).toHaveTextContent('No price of AAPL: type one');
  await user.clear(screen.getByLabelText('Units (of 10)'));
  expect(screen.getByText('Type the units above 0.')).toBeInTheDocument();
  expect(screen.queryByRole('alert')).toBeNull();
});

test('what you wrote of the symbol and the rules selling it now breaks (RM9)', async () => {
  const checks: unknown[] = [];
  stubApi({
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/ledger/holdings': {
      body: {
        holdings: [{ ...HOLDING, account_id: 1, units: 10 }],
        cash: [],
        balances: [],
        warnings: [],
      },
    },
    '/api/ledger/sale': (_url, init) =>
      jsonResponse(answer(JSON.parse(init?.body as string) as LedgerSaleIn)),
    '/api/ledger/theses': {
      body: {
        symbols: [
          {
            symbol: 'AAPL',
            held: true,
            bought: '2025-01-02',
            versions: [
              { written: '2025-01-02', why: 'Cheap', sell_when: 'Dear', review: '2027-01-02' },
            ],
          },
        ],
        next_review: '2027-12-23',
      },
    },
    '/api/ledger/rules/check': (_url, init) => {
      checks.push(JSON.parse(init?.body as string));
      return jsonResponse([{ rule: 'held', number: 30, limit: 90, since: true }]);
    },
  });
  open();
  expect(await screen.findByLabelText('Your thesis')).toHaveTextContent(
    'You bought AAPL because: CheapYou wrote that this would make you sell: Dear',
    { normalizeWhitespace: true },
  );
  expect(await screen.findByRole('status', { name: 'Your rules it breaks' })).toHaveTextContent(
    'This breaks a rule of yours:Held 30 days (at least 90)',
  );
  expect(checks).toMatchObject([
    {
      transaction: { account_id: 1, kind: 'sell', symbol: 'AAPL', units: 10, amount: 2000, fee: 3 },
      thesis: false,
    },
  ]);
});
