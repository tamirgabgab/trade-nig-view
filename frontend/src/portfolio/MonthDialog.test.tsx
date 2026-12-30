import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';

import type {
  LedgerAccount,
  LedgerGoals,
  LedgerMonthReport,
  LedgerNetWorth,
  LedgerTransaction,
} from '../api/ledger.ts';
import { localToday, monthName, shiftMonth } from '../components/lessonsView.ts';
import { PORTFOLIO_DEFAULTS } from '../store/portfolioSettings.ts';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { MonthDialog } from './MonthDialog.tsx';

const LAST = shiftMonth(localToday().slice(0, 7), -1);
const ACCOUNT = { id: 1, name: 'Broker', kind: 'brokerage', currency: 'ILS' } as LedgerAccount;
const BUY = {
  id: 5,
  account_id: 1,
  day: `${LAST}-05`,
  kind: 'buy',
  symbol: 'AAPL',
  units: 3,
  price: 100,
  amount: null,
  currency: 'USD',
  fee: 2,
  tax: 0,
} as LedgerTransaction;
const REPORT: LedgerMonthReport = {
  currency: 'ILS',
  start: `${LAST}-01`,
  end: `${LAST}-28`,
  over: true,
  way: {
    start: 1000,
    put_in: 200,
    prices: 40,
    dollar: 10,
    dividends: 6,
    interest: 0,
    fees: -5,
    tax: -1,
    value: 1250,
  },
  profit: 50,
  ret: 0.045,
  benchmark: 'S&P 500 TR',
  benchmark_ret: 0.031,
  days: [`${LAST}-01`, `${LAST}-28`],
  value: [1000, 1250],
  put: [1000, 1200],
  lines: [
    {
      kind: 'holding',
      name: 'AAPL',
      account_id: null,
      value: 1000,
      total: 47,
      price: 36,
      dollar: 10,
      dividends: 6,
      fees: -5,
    },
  ],
  transactions: [BUY],
  warnings: ['PRIV: no price, counted at its cost'],
};
const WORTH: LedgerNetWorth = {
  days: ['2020-01-01', `${LAST}-28`, localToday()],
  parts: [{ group: 'portfolio', values: [900, 1250, 9999] }],
  apartment: null,
  mortgage: [],
  assets: [],
  loans: [],
  warnings: [],
};
const GOALS = { goals: [], accounts: [], warnings: [] } as unknown as LedgerGoals;
const NO_AWARDS = { awards: [], warnings: [] };

const asked: URL[] = [];
const printer = vi.fn();
beforeEach(() => {
  asked.length = 0;
  printer.mockClear();
  vi.stubGlobal('print', printer);
  stubApi({
    '/api/ledger/month': (url: URL) => {
      asked.push(url);
      return jsonResponse(REPORT);
    },
    '/api/ledger/net-worth': { body: WORTH },
    '/api/ledger/goals': { body: GOALS },
    '/api/ledger/employer': { body: NO_AWARDS },
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  useSettingsStore.setState({ portfolio: PORTFOLIO_DEFAULTS });
  usePortfolioScope.setState({ apartment: null });
});

const show = (account: LedgerAccount | null = null) =>
  renderWithQuery(
    <MonthDialog
      account={account}
      accounts={[ACCOUNT]}
      transactions={[BUY]}
      onClose={() => undefined}
    />,
  );
const sheet = () => within(document.querySelector<HTMLElement>('article') ?? document.body);
const print = async () => {
  fireEvent.click(await screen.findByRole('button', { name: 'Print' }));
  await waitFor(() => {
    expect(printer).toHaveBeenCalledOnce();
  });
};

it('prints the last full month: the tabs’ numbers, the holdings and the transactions', async () => {
  show();
  await print();
  expect(asked[0]?.searchParams.get('month')).toBe(LAST);
  const at = sheet();
  expect(at.getByText(`${monthName(LAST)} · every real account`)).toBeInTheDocument();
  const summary = within(at.getByLabelText('Summary'));
  expect(summary.getByText('+₪50.00')).toBeInTheDocument();
  expect(summary.getByText('+4.50%')).toBeInTheDocument();
  expect(summary.getByText('+3.10%')).toBeInTheDocument();
  const row = (label: string, r: number) =>
    [...(at.getByLabelText(label).querySelectorAll('tbody tr')[r]?.children ?? [])].map(
      (c) => c.textContent,
    );
  expect(row('Holdings', 0)).toEqual([
    'AAPL', '₪1,000.00', '80.00%', '+₪36.00', '+₪10.00', '+₪6.00', '−₪5.00', '+₪47.00',
  ]); // prettier-ignore
  expect(row('Transactions', 0).slice(1, 6)).toEqual(['Broker', 'Buy', 'AAPL', '3', '$100.00']);
  // The net worth of the month's end, not today's.
  expect(row('Net worth', 1)).toEqual(['Net worth', '₪900.00', '₪1,250.00', '+₪350.00']);
  expect(at.getByText(/PRIV: no price, counted at its cost/)).toBeInTheDocument();
  // The browser's dialog closed: the sheet goes away and the window stays.
  act(() => {
    window.dispatchEvent(new Event('afterprint'));
  });
  expect(document.querySelector('article')).toBeNull();
  expect(screen.getByRole('dialog', { name: 'Monthly report' })).toBeInTheDocument();
});

it('leaves out a part with no tick, and keeps the ticks for the next time', async () => {
  show();
  fireEvent.click(screen.getByRole('checkbox', { name: 'Transactions' }));
  fireEvent.click(screen.getByRole('checkbox', { name: 'Net worth' }));
  expect(useSettingsStore.getState().portfolio.report_parts).toEqual([
    'summary',
    'chart',
    'goals',
    'holdings',
  ]);
  await print();
  expect(sheet().queryByLabelText('Transactions')).toBeNull();
  expect(sheet().queryByLabelText('Net worth')).toBeNull();
  expect(sheet().getByLabelText('Holdings')).toBeInTheDocument();
});

it('of one account has no net worth and no goals, whose ticks stay as they were', async () => {
  show(ACCOUNT);
  const worth = screen.getByRole('checkbox', { name: /^Net worth/ });
  expect(worth).toBeDisabled();
  expect(worth).not.toBeChecked();
  await print();
  expect(asked[0]?.searchParams.get('account_id')).toBe('1');
  expect(sheet().queryByLabelText('Net worth')).toBeNull();
  expect(useSettingsStore.getState().portfolio.report_parts).toEqual(
    PORTFOLIO_DEFAULTS.report_parts,
  );
});

it('hides the amounts on paper while Hide amounts is on, and keeps the percents', async () => {
  const { privacy } = useSettingsStore.getState();
  useSettingsStore.getState().set({ privacy: { ...privacy, hide_amounts: true } });
  show();
  await print();
  const text = document.querySelector('article')?.textContent ?? '';
  expect(text).toContain('••••');
  expect(text).toContain('+4.50%');
  expect(text).not.toMatch(/1,250|1,000|350\.00/);
  useSettingsStore.getState().set({ privacy });
});

it('says on paper which apartment is in the net worth, and what is not counted in it', async () => {
  stubApi({
    '/api/ledger/month': { body: REPORT },
    '/api/ledger/goals': { body: GOALS },
    '/api/ledger/employer': { body: NO_AWARDS },
    '/api/ledger/net-worth': { body: { ...WORTH, warnings: ['Boat: no rate, not counted'] } },
    // Its scenario cannot be read, so the net worth is without it.
    '/api/planner/scenarios': {
      body: { scenarios: [{ name: 'Flat', revision: 1, updated_at: '2026-12-01T00:00:00Z' }] },
    },
  });
  show();
  expect(await screen.findByRole('option', { name: 'Scenario: Flat' })).toBeInTheDocument();
  await print();
  const text = document.querySelector('article')?.textContent ?? '';
  expect(text).toMatch(/Without the apartment of the Planner’s scenario “Flat”, which could not/);
  expect(text).toContain('Boat: no rate, not counted');
});

it('has the apartment chosen in Net worth', async () => {
  usePortfolioScope.setState({ apartment: '' });
  show();
  await print();
  expect(document.querySelector('article')?.textContent).not.toContain('partment');
});

it('says why a month could not be read, and prints nothing', async () => {
  stubApi({
    '/api/ledger/month': { status: 422, body: { detail: 'No dollar rate' } },
    '/api/ledger/net-worth': { body: WORTH },
    '/api/ledger/goals': { body: GOALS },
    '/api/ledger/employer': { body: NO_AWARDS },
  });
  show();
  expect(await screen.findByText(/No dollar rate/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Print' })).toBeDisabled();
});

const worthRow = (r: number) =>
  [...(sheet().getByLabelText('Net worth').querySelectorAll('tbody tr')[r]?.children ?? [])].map(
    (c) => c.textContent,
  );

it('says that the employer’s vested shares are not in the net worth (DH9)', async () => {
  stubApi({
    '/api/ledger/month': { body: REPORT },
    '/api/ledger/net-worth': { body: WORTH },
    '/api/ledger/goals': { body: GOALS },
    '/api/ledger/employer': { body: { ...NO_AWARDS, awards: [{ symbol: 'NVDA' }] } },
  });
  show();
  await print();
  expect(sheet().getByText(/Without the employer’s vested shares/)).toBeInTheDocument();
});

it('does not count what was owned before the portfolio’s first month as its change (DH9)', async () => {
  const parts: LedgerNetWorth['parts'] = [
    { group: 'portfolio', values: [1250] },
    { group: 'vehicle', values: [5000] },
  ];
  stubApi({
    '/api/ledger/month': { body: REPORT },
    '/api/ledger/net-worth': { body: { ...WORTH, days: [`${LAST}-05`], parts } },
    '/api/ledger/goals': { body: GOALS },
    '/api/ledger/employer': { body: NO_AWARDS },
  });
  show();
  await print();
  expect(worthRow(0).slice(1)).toEqual(['₪0.00', '₪1,250.00', '+₪1,250.00']);
  expect(worthRow(1).slice(1)).toEqual(['—', '₪5,000.00', '—']);
  expect(worthRow(2).slice(1)).toEqual(['—', '₪6,250.00', '—']);
});

it('waits for the numbers to be read again after a change of the ledger (DH9)', async () => {
  let answer: () => void = () => undefined;
  let reads = 0;
  stubApi({
    '/api/ledger/month': () => {
      reads += 1;
      if (reads === 1) return jsonResponse(REPORT);
      return new Promise<Response>((done) => {
        answer = () => {
          done(jsonResponse(REPORT));
        };
      });
    },
    '/api/ledger/net-worth': { body: WORTH },
    '/api/ledger/goals': { body: GOALS },
    '/api/ledger/employer': { body: NO_AWARDS },
  });
  const { client } = show();
  expect(await screen.findByRole('button', { name: 'Print' })).toBeEnabled();
  act(() => {
    void client.invalidateQueries();
  });
  expect(await screen.findByRole('button', { name: 'Reading the month…' })).toBeDisabled();
  await waitFor(() => {
    expect(reads).toBe(2);
  });
  answer();
  expect(await screen.findByRole('button', { name: 'Print' })).toBeEnabled();
});
