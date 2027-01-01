import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useIssuerStore } from '../store/issuerStore.ts';
import { savedNow } from '../store/settingsSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { legendOf } from '../components/pageChart/chartPng.ts';
import { localToday } from '../components/lessonsView.ts';
import { LOSS_MODES } from '../store/taxSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { AllocationTab } from './AllocationTab.tsx';
import { IncomeTab } from './IncomeTab.tsx';
import { RiskTab } from './RiskTab.tsx';
import { TargetsDialog } from './TargetsDialog.tsx';
import { TermsDialog } from './TermsDialog.tsx';

vi.mock('../store/settingsSync.ts', async (actual) => ({
  ...(await actual<typeof import('../store/settingsSync.ts')>()),
  savedNow: vi.fn(() => Promise.resolve()),
}));

const BROKER = { id: 1, name: 'Broker', currency: 'ILS', kind: 'brokerage' } as const;
const group = (name: string, value: number, weight: number, target: number | null) => ({
  name,
  value,
  weight,
  target,
  drift: target === null ? null : weight - target,
  drift_value: target === null ? null : value - target * 10_000,
});
const ALLOCATION = {
  as_of: '2026-06-01',
  total: 10_000,
  dimensions: {
    holding: [group('AAA', 7000, 0.7, 0.6), group('Cash', 3000, 0.3, 0.4)],
    asset_type: [group('Stocks', 7000, 0.7, null), group('Cash', 3000, 0.3, null)],
    sector: [],
    currency: [],
    account: [],
  },
  targets: { holding: { AAA: 60, Cash: 40 } },
  active: 'holding',
  tradable: [1],
  warnings: [],
};
const trade = {
  account_id: 1,
  symbol: 'AAA',
  side: 'sell',
  units: 10,
  price: 100,
  currency: 'ILS',
  group: 'AAA',
  gross: 1000,
  fee: 5,
  gross_ils: 1000,
  fee_ils: 5,
  taxable: 400,
  tax: 100,
  reason: '',
};
const PLAN = {
  trades: [trade],
  conversions: [],
  dropped: [{ ...trade, symbol: 'BBB', units: 1, gross: 50, reason: 'Below the smallest trade' }],
  tax_by_account: [{ account_id: 1, tax: 100 }],
  fees: 5,
  tax: 100,
  cost: 105,
  unfilled: [],
  before: ALLOCATION.dimensions.holding,
  after: [group('AAA', 6000, 0.6, 0.6), group('Cash', 4000, 0.4, 0.4)],
  warnings: [],
};

let sent: { method: string; path: string; body: unknown }[] = [];

function record(url: URL, init: RequestInit | undefined) {
  sent.push({
    method: init?.method ?? 'GET',
    path: url.pathname,
    body: typeof init?.body === 'string' ? JSON.parse(init.body) : null,
  });
}

beforeEach(() => {
  sent = [];
  stubApi({
    '/api/ledger/allocation': { body: ALLOCATION },
    '/api/ledger/plan': (url, init) => {
      record(url, init);
      return jsonResponse(PLAN);
    },
    '/api/ledger/targets/holding': (url, init) => {
      record(url, init);
      return Promise.resolve(new Response(null, { status: 204 }));
    },
    '/api/ledger/accounts/1/terms': (url, init) => {
      record(url, init);
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
});

test('the allocation shows each group against its target, by the active dimension', async () => {
  renderWithQuery(<AllocationTab accounts={[BROKER]} />);
  const table = await screen.findByRole('table', { name: 'Allocation by holding' });
  const aaa = within(table).getByRole('row', { name: /AAA/ });
  expect(aaa).toHaveTextContent('70.00%');
  expect(aaa).toHaveTextContent('60.00%');
  expect(aaa).toHaveTextContent('10.00%');
  await userEvent.click(screen.getByRole('radio', { name: 'Asset type' }));
  expect(await screen.findByRole('table', { name: 'Allocation by asset type' })).toHaveTextContent(
    'Stocks',
  );
});

test('the allocation over time: each group’s share of the day, or its shekels (DH5)', async () => {
  const user = userEvent.setup();
  const asked: string[] = [];
  stubApi({
    '/api/ledger/allocation': { body: ALLOCATION },
    '/api/ledger/allocation/days': (url) => {
      asked.push(url.search);
      return Promise.resolve(
        jsonResponse({
          days: ['2025-12-30', '2025-12-31', '2026-06-01'],
          groups: [
            { name: 'AAA', values: [0, 6000, 7000] },
            { name: 'Cash', values: [0, 3000, 2000] },
          ],
          rest: { name: '4 others', values: [0, 1000, 1000] },
        }),
      );
    },
    '/api/ledger/employer': { body: { awards: [], exposure: [], warnings: [] } },
  });
  renderWithQuery(<AllocationTab accounts={[BROKER]} />);
  const over = within(await screen.findByRole('region', { name: 'Allocation over time' }));
  const table = await over.findByRole('table', {
    name: 'Since the year began, by holding',
  });
  const cells = (name: RegExp) =>
    within(within(table).getByRole('row', { name }))
      .getAllByRole('cell')
      .map((c) => c.textContent);
  expect(within(table).getByRole('columnheader', { name: '31/12/2025' })).toBeInTheDocument();
  expect(cells(/^AAA/)).toEqual(['60.00%', '70.00%', '+10.00']);
  expect(cells(/^4 others/)).toEqual(['10.00%', '10.00%', '0.00']);
  expect(over.getByRole('img', { name: /in percent: AAA, Cash, 4 others/ })).toBeInTheDocument();
  expect(
    over.getByText(/^01\/06\/2026 · AAA 70.00% · Cash 20.00% · 4 others 10.00%$/),
  ).toBeVisible();

  // The PNG names each area, in its own colour.
  const drawn = legendOf(over.getByRole('img') as unknown as SVGSVGElement);
  expect(drawn.map((k) => k.name)).toEqual(['AAA', 'Cash', '4 others']);

  await user.click(over.getByRole('radio', { name: 'Shekels' }));
  expect(cells(/^AAA/)).toEqual(['₪6,000.00', '₪7,000.00', '+₪1,000.00']);
  expect(over.getByText(/are today’s on every day/)).toBeInTheDocument();
  await user.click(screen.getByRole('radio', { name: 'Asset type' }));
  await screen.findByRole('table', { name: 'Since the year began, by asset type' });
  expect(asked).toEqual(['?dimension=holding', '?dimension=asset_type']);
});

test('the income by month and by year: the tax on it, and ahead what was announced (DH5)', async () => {
  const user = userEvent.setup();
  const month = localToday().slice(0, 7);
  stubApi({
    '/api/ledger/income': {
      body: {
        ...empty,
        months: [
          {
            month: '2025-03',
            gross: 100,
            withheld: 25,
            net: 75,
            interest: 0,
            interest_withheld: 0,
          },
          { month: '2025-09', gross: 50, withheld: 0, net: 50, interest: 34, interest_withheld: 6 },
        ],
        expected: [
          {
            day: `${month}-28`,
            pay_date: null,
            symbol: 'AAA',
            per_share: 1,
            units: 10,
            amount: 10,
            currency: 'ILS',
            amount_ils: 10,
          },
        ],
      },
    },
  });
  renderWithQuery(<IncomeTab />);
  const chart = await screen.findByRole('region', { name: 'Income over time' });
  const bars = (when: string) =>
    [...chart.querySelectorAll(`[data-bar="${when}"] rect`)].map((r) =>
      r.getAttribute('data-series'),
    );
  expect(bars('2025-03')).toEqual(['Received', 'Tax withheld']);
  expect(bars('2025-04')).toEqual([]);
  expect(bars(month)).toEqual(['Announced, before tax']);
  // The last month with something in it, until the pointer is on another.
  expect(chart).toHaveTextContent(
    '09/2025 · Received ₪84.00 (dividends ₪50.00, interest ₪34.00) · Tax withheld ₪6.00',
  );
  expect(chart).toHaveTextContent('Announced, before tax');
  await user.click(within(chart).getByRole('radio', { name: 'Year' }));
  expect(bars('2025')).toEqual(['Received', 'Tax withheld']);
  expect(chart).toHaveTextContent('2025 · Received ₪159.00');
  expect(within(chart).getByRole('img')).toHaveAccessibleName(/by year, 2025 to/);
  const years = within(screen.getByRole('table', { name: 'Dividends by year' }));
  expect(years.getByRole('columnheader', { name: 'Tax withheld from it' })).toBeInTheDocument();
});

test('the targets dialog saves only a total of 100%', async () => {
  renderWithQuery(<AllocationTab accounts={[BROKER]} />);
  await userEvent.click(await screen.findByRole('button', { name: 'Edit targets' }));
  const dialog = await screen.findByRole('dialog', { name: 'Targets by holding' });
  const aaa = within(dialog).getByRole('textbox', { name: 'Target for AAA' });
  expect(aaa).toHaveValue('60');
  await userEvent.clear(aaa);
  await userEvent.type(aaa, '50');
  expect(within(dialog).getByRole('button', { name: 'Save targets' })).toBeDisabled();
  await userEvent.clear(aaa);
  await userEvent.type(aaa, '55');
  const cash = within(dialog).getByRole('textbox', { name: 'Target for Cash' });
  await userEvent.clear(cash);
  await userEvent.type(cash, '45');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save targets' }));
  await waitFor(() => {
    expect(sent).toContainEqual({
      method: 'PUT',
      path: '/api/ledger/targets/holding',
      body: { weights: { AAA: 55, Cash: 45 }, active: true },
    });
  });
});

test('a plan is asked for and listed with its fees, tax and what was left out', async () => {
  vi.mocked(savedNow).mockClear();
  renderWithQuery(<AllocationTab accounts={[BROKER]} />);
  await userEvent.click(await screen.findByRole('radio', { name: 'With sales' }));
  await userEvent.type(screen.getByRole('textbox', { name: 'New money (₪)' }), '500');
  await userEvent.click(screen.getByRole('button', { name: 'Make plan' }));
  const trades = await screen.findByRole('table', { name: 'Planned trades' });
  expect(within(trades).getByRole('row', { name: /AAA/ })).toHaveTextContent('Sell');
  expect(within(trades).getByRole('row', { name: /AAA/ })).toHaveTextContent('₪100.00');
  expect(screen.getByLabelText('Plan cost')).toHaveTextContent('total cost ₪105.00');
  expect(screen.getByRole('table', { name: 'Trades left out' })).toHaveTextContent(
    'Below the smallest trade',
  );
  expect(sent).toContainEqual({
    method: 'POST',
    path: '/api/ledger/plan',
    body: { dimension: 'holding', mode: 'with_sales', new_money: 500, account_id: 1 },
  });
  expect(savedNow).toHaveBeenCalled(); // the settings it reads are saved first
});

test('a Cash target can be added in any case where no cash is held', async () => {
  renderWithQuery(
    <TargetsDialog
      dimension="holding"
      label="Holding"
      groups={[group('AAA', 10_000, 1, null)]}
      saved={undefined}
      onClose={() => undefined}
    />,
  );
  await userEvent.type(screen.getByRole('textbox', { name: 'Add a symbol' }), 'cash');
  await userEvent.click(screen.getByRole('button', { name: 'Add' }));
  expect(screen.getByRole('textbox', { name: 'Target for Cash' })).toBeInTheDocument();
});

test('the fees and exemption of an account are saved, the kind by default', async () => {
  const closed = vi.fn();
  renderWithQuery(<TermsDialog account={BROKER} terms={undefined} onClose={closed} />);
  const dialog = screen.getByRole('dialog', { name: 'Fees & tax: Broker' });
  expect(within(dialog).getByRole('combobox', { name: 'Capital-gains tax' })).toHaveDisplayValue(
    'By its kind (taxable)',
  );
  const min = within(dialog).getByRole('textbox', { name: 'Smallest fee (₪)' });
  await userEvent.clear(min);
  await userEvent.type(min, '15');
  await userEvent.selectOptions(
    within(dialog).getByRole('combobox', { name: 'Capital-gains tax' }),
    'yes',
  );
  const withheld = within(dialog).getByRole('combobox', { name: "Israel's tax at a sale" });
  expect(withheld).toHaveDisplayValue('By its currency (withheld)');
  await userEvent.selectOptions(withheld, 'Not withheld');
  await userEvent.click(within(dialog).getByRole('checkbox', { name: 'A US broker holds it' }));
  await userEvent.click(within(dialog).getByRole('button', { name: 'Save fees & tax' }));
  await waitFor(() => {
    expect(closed).toHaveBeenCalled();
  });
  expect(sent).toContainEqual({
    method: 'PUT',
    path: '/api/ledger/accounts/1/terms',
    body: { fee_min: 15, fee_pct: 0, tax_exempt: true, tax_withheld: false, us_broker: true },
  });
});

const check = (rule: string, name: string, value: number, threshold: number) => ({
  rule,
  name,
  value,
  threshold,
  over: value > threshold ? [name] : [],
  fired: value > threshold,
  speaks: rule === 'holding' || rule === 'us_assets',
  told: rule === 'holding' ? '2026-06-01' : null,
  again_below: rule === 'us_assets' ? 57_000 : threshold - 0.01,
});

test('the risk tab shows each rule with its number and message, and the VaR in shekels', async () => {
  const checks = vi.fn();
  stubApi({
    '/api/ledger/var': {
      body: { level: 0.95, ahead: [], missing: [], today: [], was: [], warnings: [] },
    },
    '/api/ledger/guard/check': () => {
      checks();
      return jsonResponse({ messages: 2 });
    },
    '/api/ledger/risk': {
      body: {
        level: 0.95,
        covered: 10_000,
        riskless: 3000,
        periods: 252,
        start: '2025-06-02',
        end: '2026-06-01',
        var_normal: 0.02,
        es_normal: 0.025,
        var_historical: 0.021,
        es_historical: 0.03,
        lines: [{ name: 'AAA', value: 7000, weight: 0.7, normal: 0.02, historical: 0.021 }],
        excluded: [{ name: 'ZZZ', value: 500, reason: 'No bars' }],
        checks: [
          check('holding', 'AAA', 0.7, 0.2),
          check('currency', 'ILS', 1, 0.7),
          check('sector', 'Energy', 0.3, 0.4),
          check('var_share', 'AAA', 1, 0.3),
          check('top5', 'AAA', 0.7, 0.6),
          check('drift', '', 0, 0.05),
          check('us_assets', 'US assets', 45_000, 60_000),
        ],
        checked: '2026-06-01',
        us_assets: {
          lines: [
            { symbol: 'AAA', name: 'Alpha', value: 40_000, checked: true },
            { symbol: 'BBB', name: null, value: 5000, checked: false },
          ],
          total: 45_000,
          limit: 60_000,
          cash: 1234.5,
        },
        idle_cash: { ils: 3000, usd: 370, weight: 0.337, rate: 0.045, earns: 135 },
        note: null,
        warnings: [],
      },
    },
  });
  renderWithQuery(<RiskTab />);
  const rules = await screen.findByRole('table', { name: 'Warning rules' });
  expect(within(rules).getByRole('row', { name: /Largest holding/ })).toHaveTextContent(
    /AAA70\.00%20\.00%AboveSent .*2026/,
  );
  expect(within(rules).getByRole('row', { name: /Largest sector/ })).toHaveTextContent('WithinOff');
  expect(within(rules).getByRole('row', { name: /US assets/ })).toHaveTextContent(
    '$45,000.00$60,000.00WithinOn',
  );
  const us = screen.getByRole('table', { name: 'US assets' });
  expect(within(us).getByRole('row', { name: /BBB/ })).toHaveTextContent('US, not confirmed');
  expect(screen.getByText(/Together \$45,000\.00 of \$60,000\.00/)).toHaveTextContent(
    'Dollar cash at a US broker: $1,234.50, not in the sum',
  );
  expect(screen.getByRole('region', { name: 'Idle cash' })).toHaveTextContent(
    '₪3,000.00 in shekels and ₪370.00 worth of dollars',
  );
  expect(screen.getByRole('region', { name: 'Idle cash' })).toHaveTextContent(
    'rate, 4.50%, is ₪135.00 before tax',
  );
  await userEvent.click(screen.getByRole('button', { name: 'Check now' }));
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('Checked: 2 new messages');
  });
  expect(checks).toHaveBeenCalledOnce();
  const tail = screen.getByRole('table', { name: 'VaR and ES' });
  expect(within(tail).getByRole('row', { name: /Normal/ })).toHaveTextContent('₪200.00');
  expect(screen.getByLabelText('Left out of the VaR')).toHaveTextContent('ZZZ (₪500.00): No bars');
});

test('the income tab sums the dividends by year and saves the carried loss', async () => {
  stubApi({
    '/api/ledger/income': {
      body: {
        months: [
          {
            month: '2025-03',
            gross: 100,
            withheld: 25,
            net: 75,
            interest: 0,
            interest_withheld: 0,
          },
          {
            month: '2025-09',
            gross: 50,
            withheld: 0,
            net: 50,
            interest: 7.5,
            interest_withheld: 0,
          },
          { month: '2025-10', gross: 0, withheld: 0, net: 0, interest: 2, interest_withheld: 0 },
        ],
        expected: [
          {
            day: '2026-07-10',
            pay_date: null,
            symbol: 'AAA',
            per_share: 0.26,
            units: 2.4,
            amount: 0.62,
            currency: 'USD',
            amount_ils: 2.3,
          },
        ],
        not_covered: ['LUMI.TA'],
        years: [
          {
            year: 2025,
            gains: 1000,
            losses: -200,
            net: 800,
            carried_in: 0,
            dividends: 150,
            withheld: 25,
            against_dividends: 0,
            refund: 0,
            taxable: 800,
            tax: 200,
            owed: 12,
            foreign_left: 750,
            foreign_left_until: 2030,
            carried_out: 0,
            tax_paid: 150,
            advance_paid: 80,
            left_to_pay: -30,
            unknown: 0,
          },
        ],
        carried_loss: null,
        losses: LOSS_MODES.law,
        securities: [],
        tax_base: 'law',
        not_modelled: ['The surtax'],
        warnings: [],
      },
    },
    '/api/ledger/carried-loss': (url, init) => {
      record(url, init);
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
  renderWithQuery(<IncomeTab />);
  const years = await screen.findByRole('table', { name: 'Dividends by year' });
  expect(within(years).getByRole('row', { name: /2025/ })).toHaveTextContent(
    '2025₪150.00₪25.00₪125.00₪9.50',
  );
  expect(within(years).getByRole('columnheader', { name: 'Interest, net' })).toBeVisible();
  expect(screen.getByText(/Not covered \(no calendar dividends\): LUMI\.TA/)).toBeInTheDocument();
  // A part of a unit is not rounded away (RM11).
  expect(
    within(screen.getByRole('table', { name: 'Announced dividends' })).getByRole('row', {
      name: /AAA/,
    }),
  ).toHaveTextContent('$0.262.40$0.62₪2.30');
  const tax = screen.getByRole('table', { name: 'Tax years' });
  expect(within(tax).getByRole('row', { name: /2025/ })).toHaveTextContent('₪200.00');
  expect(within(tax).getByRole('columnheader', { name: 'Left to pay' })).toBeVisible();
  expect(within(tax).getByRole('columnheader', { name: 'Foreign tax left' })).toBeVisible();
  expect(within(tax).getByRole('cell', { name: '₪750.00 (until 2030)' })).toBeVisible();
  expect(within(tax).getByRole('row', { name: /2025/ })).toHaveTextContent('₪80.00−₪30.00');
  // What an account with no Israeli tax withheld still owes (RM11).
  expect(
    within(tax).getByRole('columnheader', { name: 'Still owed on dividends and interest' }),
  ).toBeVisible();
  expect(within(tax).getByRole('row', { name: /2025/ })).toHaveTextContent('₪12.00');
  expect(screen.getAllByText('Estimated')).toHaveLength(4); // the tax year, the list, the years, the papers
  await userEvent.type(
    screen.getByRole('textbox', { name: 'Loss carried from before the ledger (₪)' }),
    '300',
  );
  const year = screen.getByRole('textbox', { name: 'Enters the year' });
  await userEvent.clear(year);
  await userEvent.type(year, '2024');
  await userEvent.click(screen.getByRole('button', { name: 'Save carried loss' }));
  await waitFor(() => {
    expect(sent).toContainEqual({
      method: 'PUT',
      path: '/api/ledger/carried-loss',
      body: { amount: 300, year: 2024 },
    });
  });
});

const empty = {
  months: [],
  expected: [],
  not_covered: [],
  years: [],
  carried_loss: null,
  losses: LOSS_MODES.law,
  securities: [],
  tax_base: 'law',
  not_modelled: [],
  warnings: [],
};

test('the income is asked again, after the save, when the tax rates or the loss rules change', async () => {
  stubApi({
    '/api/ledger/income': (url, init) => {
      record(url, init);
      return jsonResponse(empty);
    },
  });
  vi.mocked(savedNow).mockClear();
  renderWithQuery(<IncomeTab />);
  await waitFor(() => {
    expect(sent).toHaveLength(1);
  });
  const { planner, set } = useSettingsStore.getState();
  act(() => {
    set({ planner: { ...planner, gains_tax_pct: planner.gains_tax_pct + 3 } });
  });
  await waitFor(() => {
    expect(sent).toHaveLength(2);
  });
  act(() => {
    const now = useSettingsStore.getState().planner;
    set({ planner: { ...now, losses: LOSS_MODES.strict } });
  });
  await waitFor(() => {
    expect(sent).toHaveLength(3);
  });
  expect(savedNow).toHaveBeenCalledTimes(18); // the tax year, now or wait, the year-end list, the papers and the costs are asked again with it
});

test('a security is set by its row, a change on top of the last, and Confirm all keeps both', async () => {
  let securities = [
    { symbol: 'CHKP', name: 'Check Point', kind: 'share', country: 'US', checked: false },
    { symbol: 'KSM', name: null, kind: 'fund', country: 'IL', checked: false },
    { symbol: 'SPY', name: null, kind: 'fund', country: 'US', checked: true },
  ];
  let answer: () => void = () => undefined;
  const waited = new Promise<void>((resolve) => {
    answer = resolve;
  });
  stubApi({
    '/api/ledger/income': () =>
      Promise.resolve(Response.json({ ...empty, securities, losses: LOSS_MODES.lenient })),
    '/api/ledger/securities': async (url, init) => {
      if (init?.method !== 'PUT') return Response.json({ CHKP: { kind: 'share', country: 'IL' } });
      record(url, init);
      const body = JSON.parse(init.body as string) as Record<string, object>;
      await waited;
      securities = securities.map((s) => ({ ...s, ...body[s.symbol] }));
      return new Response(null, { status: 204 });
    },
  });
  renderWithQuery(<IncomeTab />);
  const table = await screen.findByRole('table', { name: 'Securities' });
  expect(within(table).getAllByText('Not checked')).toHaveLength(2);
  await userEvent.selectOptions(
    within(table).getByRole('combobox', { name: "Issuer's country of CHKP" }),
    'Israel',
  );
  // Before the page has read the first change back: no later change undoes it, another row's too.
  await userEvent.selectOptions(
    within(table).getByRole('combobox', { name: 'Kind of CHKP' }),
    'Fund or ETF',
  );
  await userEvent.selectOptions(
    within(table).getByRole('combobox', { name: 'Kind of SPY' }),
    'Share',
  );
  expect(sent.filter((r) => r.path === '/api/ledger/securities')).toHaveLength(1); // one at a time
  answer();
  const confirm = screen.getByRole('button', { name: 'Confirm all' });
  await waitFor(() => {
    expect(confirm).toBeEnabled();
  });
  await userEvent.click(confirm);
  await waitFor(() => {
    expect(sent.filter((r) => r.path === '/api/ledger/securities').map((r) => r.body)).toEqual([
      { CHKP: { kind: 'share', country: 'IL' } },
      { CHKP: { kind: 'fund', country: 'IL' } },
      { CHKP: { kind: 'fund', country: 'IL' }, SPY: { kind: 'share', country: 'US' } },
      { CHKP: { kind: 'fund', country: 'IL' }, KSM: { kind: 'fund', country: 'IL' } },
    ]);
  });
  // A plan run right after counts it: read back once saved, not when the Planner next opens (RM1).
  expect(useIssuerStore.getState().issuers).toEqual({ CHKP: { kind: 'share', country: 'IL' } });
  useIssuerStore.setState({ issuers: {} });
  expect(screen.getByText('Lenient')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Change tax rules' }));
  expect(useUiStore.getState().settingsSection).toBe('tax');
});

test('the targets deleted come back as they were, active or not, and a refusal is told (RM11)', async () => {
  const user = userEvent.setup();
  stubApi({
    '/api/ledger/allocation': { body: { ...ALLOCATION, active: 'sector' } },
    '/api/ledger/targets/holding': (url, init) => {
      record(url, init);
      return init?.method === 'PUT' && sent.length > 2
        ? jsonResponse({ title: 'x', status: 500, detail: 'Disk full' }, 500)
        : Promise.resolve(new Response(null, { status: 204 }));
    },
  });
  renderWithQuery(<AllocationTab accounts={[BROKER]} />);
  await user.click(await screen.findByRole('radio', { name: 'Holding' }));
  await user.click(await screen.findByRole('button', { name: 'Delete targets' }));
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('Deleted the targets by holding');
  });
  const undo = useUiStore.getState().toast?.action?.run;
  act(() => undo?.());
  await waitFor(() => {
    expect(sent.at(-1)).toEqual({
      method: 'PUT',
      path: '/api/ledger/targets/holding',
      body: { weights: ALLOCATION.targets.holding, active: false },
    });
  });
  act(() => undo?.());
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toContain('Disk full');
  });
});
