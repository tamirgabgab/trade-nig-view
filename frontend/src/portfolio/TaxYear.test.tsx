import { act, cleanup, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Fact } from '../api/explain.ts';
import type { LedgerYearEnd, LedgerYearPage } from '../api/ledger.ts';
import { useExplainStore } from '../store/explainStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { TaxYear } from './TaxYear.tsx';

const DAYS = {
  trade: '2026-12-31',
  trade_settles: '2027-01-04',
  safe: '2026-12-30',
  safe_settles: '2026-12-31',
};
/** A bank that withholds, and a broker that does not; 2,000 of the year's losses are not used. */
const PAGE: LedgerYearPage = {
  as_of: '2026-11-24',
  year: 2026,
  years: [2026, 2025],
  of: {
    year: 2026,
    gains: 10_000,
    losses: -7000,
    net: 3000,
    carried_in: 500,
    dividends: 1000,
    withheld: 250,
    against_dividends: 0,
    refund: 0,
    taxable: 2500,
    tax: 625,
    carried_out: 2300,
    tax_paid: 1400,
    unknown: 0,
    interest: 0,
    owed: 0,
    surtax: 0,
    at_risk: 0,
    more_without: 0,
    foreign_left: 0,
    foreign_left_until: 2031,
    advance_paid: 200,
    left_to_pay: -975,
  },
  due: 625,
  banks: [{ account_id: 1, name: 'Bank', assumed: true, tax: 1500, recorded: 1400 }],
  own: { accounts: ['Broker'], assumed: [], tax: 300, recorded: 0, advances: 200, left: 100 },
  between: -1175,
  unused_own: 2000,
  unused_carried: 300,
  free_gain: 1800,
  free_gain_abroad: 2300,
  surtax_room: { threshold: 721_560, income: 600_000, capital: 4000, left: 117_560 },
  income_year: 2026,
  bank_year: 'unknown',
  venues: [
    { venue: 'new_york', symbols: ['AAPL', 'SPY'], days: DAYS },
    { venue: 'london', symbols: [], days: { ...DAYS, safe: '2026-12-29' } },
    { venue: 'fund', symbols: ['5111222'], days: null },
  ],
  turned: [],
  not_modelled: [],
  warnings: [],
};
const LIST = {
  lines: [],
  nothing: [],
  min_saving: 100,
  warnings: [],
  late_symbols: [],
  together: { count: 2, saving: 500, saving_without: 500, dividends: 75 },
} as unknown as LedgerYearEnd;

const NO_WAIT = {
  lines: [],
  least: 100,
  max_days: 365,
  rate_pct: 3.25,
  next_income: null,
  warnings: [],
};
let waits: Promise<Response> | undefined;

let pages: Record<string, unknown> = {};
let list = LIST;

beforeEach(() => {
  pages = { '': PAGE };
  list = LIST;
  waits = undefined;
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
  stubApi({
    '/api/ledger/year-end': () => Promise.resolve(jsonResponse(list)),
    '/api/ledger/wait': () => waits ?? Promise.resolve(jsonResponse(NO_WAIT)),
    '/api/ledger/tax-year': (url) => {
      const page = pages[url.searchParams.get('year') ?? ''];
      return Promise.resolve(
        page === undefined ? jsonResponse({ detail: 'No such year' }, 422) : jsonResponse(page),
      );
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const row = (table: string, name: RegExp) =>
  within(screen.getByRole('table', { name: table })).getByRole('row', { name });

test('who takes the year’s tax: the bank’s line to compare, yours to pay, and what is between', async () => {
  renderWithQuery(<TaxYear />);
  await screen.findByRole('heading', { name: 'The tax year 2026, so far Estimated' });
  expect(row('What was realized', /^Losses/)).toHaveTextContent('−₪7,000.00');
  expect(row('What was realized', /^Loss carried into the year/)).toHaveTextContent('₪500.00');
  expect(
    within(screen.getByRole('table', { name: 'What was realized' })).queryByText(/Interest/),
  ).toBeNull();
  expect(row('What was realized', /^The year's tax/)).toHaveTextContent('₪625.00');
  const takes = "Who takes the year's tax";
  expect(row(takes, /^Bank:/)).toHaveTextContent('₪1,500.00₪1,400.00—');
  expect(row(takes, /^Broker:/)).toHaveTextContent('₪300.00₪200.00₪100.00');
  expect(row(takes, /^Only in a yearly return/)).toHaveTextContent('−₪1,175.00');
  expect(screen.getByText(/No bank does that/)).toHaveTextContent('not set in Fees & tax: Bank.');
});

test('the year does not wait for the later days to be compared', async () => {
  waits = new Promise<Response>(() => undefined);
  renderWithQuery(<TaxYear />);
  expect(await screen.findByRole('table', { name: 'What was realized' })).toBeVisible();
  expect(screen.getByText('Comparing with the later days…')).toBeInTheDocument();
  expect(screen.getByRole('table', { name: /^The last day to sell/ })).toBeVisible();
});

test('a holding with no price is named once, not by each table', async () => {
  const warnings = ['No price, not in the list: NOBARS (Bank)'];
  list = { ...LIST, warnings };
  waits = Promise.resolve(jsonResponse({ ...NO_WAIT, warnings: [...warnings, 'No rate'] }));
  renderWithQuery(<TaxYear />);
  expect(await screen.findByText('No rate')).toBeInTheDocument();
  expect(await screen.findAllByText(/No price, not in the list/)).toHaveLength(1);
});

test('what could still lower it is the year-end list’s, between nothing and all of it', async () => {
  renderWithQuery(<TaxYear />);
  const items = await screen.findAllByText(/2 holdings at a loss|Doing nothing|Of it,/);
  expect(items.map((x) => x.textContent)).toEqual([
    "2 holdings at a loss, sold today, would take ₪500.00 off this year's tax.",
    expect.stringContaining('costs at most ₪500.00'),
    expect.stringContaining('₪75.00 is tax of this year'),
  ]);
  await userEvent.click(screen.getByRole('button', { name: 'See the year-end list' }));
  expect(useUiStore.getState().rowGo).toMatchObject({ id: 'Year-end list' });
});

test('with no loss to sell, nothing is said of waiting', async () => {
  list = { ...LIST, together: { ...LIST.together, count: 0, saving: 0, dividends: 0 } };
  renderWithQuery(<TaxYear />);
  expect(await screen.findByText(/^No holding would lower it by ₪100\.00/)).toBeVisible();
  expect(screen.queryByText(/Doing nothing/)).toBeNull();
});

test('what the sums leave out or may lose is said beside them, as in the lists under them', async () => {
  const of = { ...PAGE.of, unknown: 2, at_risk: 900, more_without: 225 };
  pages = { '': { ...PAGE, of, warnings: ['An old price'] } };
  list = {
    ...LIST,
    late_symbols: ['CSPX.L', 'SPY'],
    warnings: ['An old price', 'No price, not in the list: PRIV'],
    together: { ...LIST.together, saving_without: 120 },
  };
  const { unmount } = renderWithQuery(<TaxYear />);
  expect(await screen.findByText(/^2 sales with no shekel cost/)).toHaveTextContent('not whole');
  expect(screen.getByText(/more tax if the losses at risk/)).toHaveTextContent('₪225.00 more tax');
  expect(await screen.findByText(/2 holdings at a loss/)).toHaveTextContent(
    '₪120.00 if the loss at risk is refused.',
  );
  expect(screen.getByText(/^A sale of CSPX\.L, SPY today/)).toHaveTextContent(
    'may settle only in January',
  );
  expect(screen.getByText('No price, not in the list: PRIV')).toBeVisible();
  expect(screen.getAllByText('An old price')).toHaveLength(1);
  unmount();
  // With nothing to sell the list is still a click away.
  list = { ...LIST, together: { ...LIST.together, count: 0 } };
  renderWithQuery(<TaxYear />);
  expect(await screen.findByRole('button', { name: 'See the year-end list' })).toBeVisible();
});

test('with losses set against nothing, they are not said to wait or to return tax', async () => {
  const { planner } = useSettingsStore.getState();
  useSettingsStore.setState({
    planner: { ...planner, losses: { ...planner.losses, set_off: false } },
  });
  pages = { '': { ...PAGE, unused_carried: 0, free_gain: 0, free_gain_abroad: 0 } };
  renderWithQuery(<TaxYear />);
  expect(await screen.findByText(/sets no loss against gains/)).toHaveTextContent('₪2,000.00');
  expect(screen.queryByText(/go on to later gains|^A gain/)).toBeNull();
});

test('what 31 December ends, both ways; the gain with no tax and the room until the surtax', async () => {
  renderWithQuery(<TaxYear />);
  await screen.findByText('Until 31 December');
  expect(screen.getByText(/this year’s losses are not used/)).toHaveTextContent(
    '₪2,000.00 of this year’s losses are not used. If you file a yearly return for 2026, they go on to later gains; if not, they end on 31 December.',
  );
  expect(screen.getByText(/carried into 2026 are not used/)).toHaveTextContent('₪300.00');
  expect(screen.getByText(/^A gain of up to/)).toHaveTextContent(
    'A gain of up to ₪1,800.00 would add no tax, and one from abroad of up to ₪2,300.00.',
  );
  expect(screen.getByText(/left until the surtax/)).toHaveTextContent('₪117,560.00 of income left');
});

test('the surtax with no account of its own, and 2% more once the portfolio passes it alone', async () => {
  const room = { threshold: 721_560, income: 0, capital: 800_000, left: -78_440 };
  const own = { ...PAGE.own, accounts: [], tax: 3922, recorded: 0, advances: 0, left: 3922 };
  pages = { '': { ...PAGE, own, surtax_room: room, of: { ...PAGE.of, surtax: 3922 } } };
  renderWithQuery(<TaxYear />);
  expect(await screen.findByText('The surtax, which no bank withholds')).toBeVisible();
  expect(screen.getByText(/above the threshold of the surtax/)).toHaveTextContent(
    'pass it alone, and pay 2% more of what is above it',
  );
});

test('above the threshold, and a loss that only a gain’s first shekel takes back', async () => {
  const room = { threshold: 721_560, income: 800_000, capital: 4000, left: -82_440 };
  pages = { '': { ...PAGE, surtax_room: room, free_gain: 0, free_gain_abroad: 0 } };
  const { unmount } = renderWithQuery(<TaxYear />);
  expect(await screen.findByText(/above the threshold of the surtax/)).toHaveTextContent(
    '₪82,440.00 above',
  );
  expect(screen.getByText(/^A gain would be taxed from its first shekel/)).toBeVisible();
  unmount();
  // Nothing is unused, and no income is typed.
  pages = {
    '': {
      ...PAGE,
      surtax_room: null,
      income_year: null,
      unused_own: 0,
      unused_carried: 0,
      free_gain: 0,
      free_gain_abroad: 0,
    },
  };
  renderWithQuery(<TaxYear />);
  expect(await screen.findByText('No loss is waiting to be used.')).toBeVisible();
  expect(screen.queryByText(/^A gain|surtax, 3%/)).toBeNull();
});

test('which year’s income the surtax is counted with, and where a year of none is typed (TX5)', async () => {
  const { unmount } = renderWithQuery(<TaxYear />);
  expect(await screen.findByText(/and the surtax, with your income of 2026/)).toBeVisible();
  expect(screen.queryByRole('button', { name: /^Type your income/ })).toBeNull();
  unmount();
  pages = { '': { ...PAGE, income_year: 2024 } };
  renderWithQuery(<TaxYear />);
  expect(await screen.findByText(/and the surtax, with your income of 2024/)).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Type your income of 2026' }));
  expect(useUiStore.getState()).toMatchObject({ modal: 'settings', settingsSection: 'tax' });
  cleanup();
  // The tax tables start in 2022: no income can be typed for a year before it.
  pages = { '': { ...PAGE, income_year: null, year: 2021 } };
  renderWithQuery(<TaxYear />);
  expect(await screen.findByText(/without the surtax, which is counted from 2022/)).toBeVisible();
  expect(screen.queryByRole('button', { name: /^Type your income/ })).toBeNull();
});

test('the last day to sell follows the bank’s answer, and a fund’s is the bank’s to say', async () => {
  const table = 'The last day to sell in the year';
  const { unmount } = renderWithQuery(<TaxYear />);
  await screen.findByRole('table', { name: table });
  expect(row(table, /^New York/)).toHaveTextContent('30/12/202631/12/202631/12/2026AAPL, SPY');
  expect(row(table, /^London/)).toHaveTextContent('29/12/2026');
  expect(row(table, /^An Israeli mutual fund/)).toHaveTextContent('Ask your bank5111222');
  await userEvent.click(screen.getByRole('button', { name: 'Set your bank’s answer' }));
  expect(useUiStore.getState().settingsSection).toBe('tax');
  unmount();
  pages = { '': { ...PAGE, bank_year: 'trade', as_of: '2026-12-31' } };
  renderWithQuery(<TaxYear />);
  await screen.findByRole('table', { name: table });
  expect(row(table, /^New York/)).toHaveTextContent('31/12/202604/01/2027AAPL, SPY');
  expect(screen.queryByRole('columnheader', { name: 'Last day of trading' })).toBeNull();
});

test('a last day that is over says so', async () => {
  pages = { '': { ...PAGE, as_of: '2026-12-31' } };
  renderWithQuery(<TaxYear />);
  const table = 'The last day to sell in the year';
  await screen.findByRole('table', { name: table });
  expect(row(table, /^New York/)).toHaveTextContent('30/12/2026, past31/12/202631/12/2026AAPL');
});

test('a year that is over is a summary; its late sales are named; a year that fails leaves the rest', async () => {
  const turned = [
    { account: 'Bank', symbol: 'AAPL', day: '2025-12-31', settles: '2026-01-02' },
    { account: 'Bank', symbol: '5113022', day: '2025-12-15', settles: null },
  ];
  const closed = { surtax_room: null, free_gain: null, free_gain_abroad: null, venues: [], turned };
  pages['2025'] = { ...PAGE, ...closed, income_year: null, year: 2025 };
  renderWithQuery(<TaxYear />);
  const year = await screen.findByLabelText('Year');
  await userEvent.selectOptions(year, '2025');
  await waitFor(() => {
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent(
      'The tax year 2025 Estimated',
    );
  });
  expect(screen.queryByText('What could still lower it')).toBeNull();
  expect(screen.queryByRole('table', { name: /last day/ })).toBeNull();
  expect(screen.getByText(/2025’s losses were not used/)).toHaveTextContent(
    'With a yearly return filed for 2025, they go on',
  );
  expect(screen.getByText(/without the surtax: no income is typed for 2025/)).toBeVisible();
  expect(screen.getByText(/^Sold in 2025, to settle in 2026/)).toHaveTextContent('ask your bank');
  expect(screen.getByText(/^AAPL in Bank/)).toHaveTextContent('settlement on 02/01/2026');
  expect(screen.getByText(/^A mutual fund, or .* settles by its own terms/)).toBeVisible();
  expect(screen.getByText(/^5113022 in Bank/)).toHaveTextContent(/sold on 15\/12\/2025$/);
  delete pages['2025'];
  delete pages[''];
  act(() => {
    const { portfolio } = useSettingsStore.getState();
    useSettingsStore.setState({ portfolio: { ...portfolio, bank_year: 'settlement' } });
  });
  expect(await screen.findByRole('alert')).toHaveTextContent('No such year');
  expect(year).toBeVisible();
});

/** The number a fact's parts make, as the page's own sums are made. */
function again({ value, parts = [] }: Fact): number {
  const [first, ...rest] = parts;
  return first === undefined ? value : rest.reduce((s, p) => s - p.value, first.value);
}

test('each sum of the page opens, and its parts make it', async () => {
  const user = userEvent.setup();
  renderWithQuery(<TaxYear />);
  await screen.findByText(/^2 holdings at a loss/);
  await user.keyboard('{Alt>}');
  const shown = async (text: string) => {
    await user.click(screen.getByText(text));
    return useExplainStore.getState().shown;
  };
  for (const [text, value] of [
    ['₪100.00', 100],
    ['−₪1,175.00', -1175],
    ['₪500.00', 500],
    ['₪2,000.00', 2000],
    ['₪300.00', 300],
    ['₪1,800.00', 1800],
    ['₪117,560.00', 117_560],
  ] as const) {
    const [first] = screen.getAllByText(text).slice(-1);
    await user.click(first as HTMLElement);
    const now = useExplainStore.getState().shown;
    expect(now?.value).toBe(value);
    expect(again(now?.of as Fact)).toBe(value);
  }
  expect(await shown('₪1,500.00')).toMatchObject({
    of: { number: 'year_tax', year: 2026, account_id: 1 },
    value: 1500,
  });
  expect(await shown('−₪7,000.00')).toMatchObject({ of: { number: 'year_losses' }, value: 7000 });
});
