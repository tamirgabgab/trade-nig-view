import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import type { LedgerAccount, LedgerDecisions } from '../api/ledger.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { DecisionsTab } from './DecisionsTab.tsx';
import type { Way } from './wayRows.ts';

const ACCOUNTS = [{ id: 7, name: 'Pension', kind: 'pension' }] as unknown as LedgerAccount[];
const LINE = { price: 0, dollar: 0, dividends: 0, fees: 0, account_id: null, name: '' };
const DATA: LedgerDecisions = {
  index: 'SPY',
  has_funds: true,
  profit: 130,
  contributions: [
    { ...LINE, kind: 'holding', name: 'AAA', value: 900, total: 100, price: 70, dollar: 30 },
    { ...LINE, kind: 'fund', account_id: 7, value: 500, total: 50, price: 50 },
    { ...LINE, kind: 'cash', value: 10, total: -8, price: -9, dollar: 1 },
    { ...LINE, kind: 'costs', value: 0, total: -12, fees: -12 },
  ],
  way: {
    start: 0,
    put_in: 1280,
    prices: 120,
    dollar: 25,
    dividends: 10,
    interest: 0,
    fees: -21,
    tax: -4,
    value: 1410,
    sale_tax: -30,
    sale_fees: -2,
  },
  days: ['2024-01-01', '2024-01-02', '2024-01-03'],
  ahead_index: [0, -5, -40],
  ahead_untouched: [],
  to_index: {
    mine: 1410,
    theirs: 1450,
    ahead: -40,
    per_one: 0.97,
    yearly: -0.02,
    ran_out: '2024-01-02',
  },
  to_untouched: null,
  after_tax: { mine: 1380, theirs: 1390, ahead: -10, my_tax: 30, their_tax: 60 },
  evidence_index: {
    months: 24,
    gap: 0.03,
    low: -0.09,
    high: 0.15,
    tracking: 0.1,
    years: 44.4,
    told: false,
  },
  evidence_untouched: {
    months: 7,
    gap: null,
    low: null,
    high: null,
    tracking: null,
    years: null,
    told: false,
  },
  years: [
    {
      year: 2024,
      mine: 0.1,
      index: 0.12,
      ahead_index: -40,
      ahead_untouched: null,
    },
  ],
  not_modelled: ['The surtax'],
  warnings: ['AAA: price carried from 2024-01-02'],
};

function stub(data = DATA) {
  const asked: string[] = [];
  stubApi({
    '/api/ledger/decisions': (url) => {
      asked.push(url.search);
      return Promise.resolve(jsonResponse(data));
    },
  });
  return asked;
}

const row = (table: string, name: RegExp) =>
  within(screen.getByRole('table', { name: table })).getByRole('row', { name });

test('the same money in the index, after tax, and what could not be computed', async () => {
  const asked = stub();
  renderWithQuery(<DecisionsTab account={null} accounts={ACCOUNTS} />);
  await screen.findByRole('table', { name: 'The same money elsewhere' });
  expect(asked).toEqual(['?currency=ILS&index=SPY&dividend_tax=true&funds=true&period=all']);
  expect(row('The same money elsewhere', /^SPY ₪/)).toHaveTextContent(
    'SPY₪1,410.00₪1,450.00−₪40.00₪0.97−2.00%',
  );
  expect(row('The same money elsewhere', /^Left untouched/)).toHaveTextContent('Not computed');
  expect(row('The same money elsewhere', /after tax/)).toHaveTextContent(
    '₪1,380.00₪1,390.00−₪10.00——',
  );
  expect(screen.getByText(/Yours is less ₪30\.00 of tax.*less ₪60\.00/)).toBeInTheDocument();
  expect(screen.getByText(/more had been taken out .* than there was/)).toHaveTextContent(
    /^SPY: from/,
  );
  expect(screen.getByText('AAA: price carried from 02/01/2024')).toBeInTheDocument();
});

test('a gap is not called skill before its range leaves zero out', async () => {
  stub();
  renderWithQuery(<DecisionsTab account={null} accounts={ACCOUNTS} />);
  await screen.findByRole('table', { name: 'Skill or luck' });
  expect(row('Skill or luck', /^SPY/)).toHaveTextContent(
    '243.00%−9.00% to 15.00%10.00%45Cannot be told from luck',
  );
  expect(row('Skill or luck', /^Left untouched/)).toHaveTextContent(
    'Not enough yet: 12 full months are needed',
  );
});

test('a gap told from luck, and one that needs more years than anyone has', async () => {
  const evidence = {
    months: 60,
    gap: 0.2,
    low: 0.1,
    high: 0.3,
    tracking: 0.1,
    years: 1,
    told: true,
  };
  stub({
    ...DATA,
    evidence_index: evidence,
    evidence_untouched: { ...evidence, gap: 0.001, low: -0.1, years: 40_000, told: false },
  });
  renderWithQuery(<DecisionsTab account={null} accounts={ACCOUNTS} />);
  await screen.findByRole('table', { name: 'Skill or luck' });
  expect(row('Skill or luck', /^SPY/)).toHaveTextContent(/1More than luck explains$/);
  expect(row('Skill or luck', /^Left untouched/)).toHaveTextContent(/Over 100Cannot be told/);
});

test('the contributions name the fund and add up to the profit', async () => {
  stub();
  renderWithQuery(<DecisionsTab account={null} accounts={ACCOUNTS} />);
  await screen.findByRole('table', { name: 'What made the profit' });
  expect(row('What made the profit', /^Pension/)).toHaveTextContent('+₪50.00');
  expect(row('What made the profit', /^Account fees and taxes/)).toHaveTextContent('−₪12.00');
  expect(row('What made the profit', /^The period's profit/)).toHaveTextContent(
    "The period's profit₪1,410.00+₪111.00+₪31.00₪0.00−₪12.00+₪130.00",
  );
});

test('the controls ask again: a day, another index, gross dividends, without the funds', async () => {
  const user = userEvent.setup();
  const asked = stub();
  renderWithQuery(<DecisionsTab account={null} accounts={ACCOUNTS} />);
  await screen.findByRole('table', { name: 'Year by year' });
  await user.click(screen.getByRole('radio', { name: 'Year to date' }));
  const symbol = screen.getByRole('textbox', { name: 'Compare with' });
  await user.clear(symbol);
  await user.type(symbol, 'eis{Enter}');
  await user.click(screen.getByRole('checkbox', { name: 'Tax its dividends' }));
  await user.click(screen.getByRole('checkbox', { name: 'With the funds' }));
  await user.type(screen.getByRole('textbox', { name: 'Or from' }), '01/06/2024{Enter}');
  await waitFor(() => {
    expect(asked.at(-1)).toBe(
      '?currency=ILS&index=EIS&dividend_tax=false&funds=false&period=ytd&start=2024-06-01',
    );
  });
  // With a day typed no period is chosen, and the one from before it can be picked again.
  const before = screen.getByRole('radio', { name: 'Year to date' });
  expect(before).not.toBeChecked();
  await user.click(before);
  await waitFor(() => {
    expect(asked.at(-1)).toBe('?currency=ILS&index=EIS&dividend_tax=false&funds=false&period=ytd');
  });
  expect(before).toBeChecked();
  // An emptied index goes back to SPY.
  await user.click(screen.getByRole('radio', { name: '1 year' }));
  await user.clear(symbol);
  await user.tab();
  await waitFor(() => {
    expect(asked.at(-1)).toBe('?currency=ILS&index=SPY&dividend_tax=false&funds=false&period=year');
  });
  expect(symbol).toHaveValue('SPY');
});

test("no amount stands under another currency's sign, or another account's name", async () => {
  const user = userEvent.setup();
  let answer = true;
  stubApi({
    '/api/ledger/decisions': () =>
      answer ? Promise.resolve(jsonResponse(DATA)) : new Promise<Response>(() => undefined),
  });
  function Page() {
    const [account, setAccount] = useState<number | null>(null);
    return (
      <>
        <button
          type="button"
          onClick={() => {
            setAccount(7);
          }}
        >
          Pension
        </button>
        <DecisionsTab account={account} accounts={ACCOUNTS} />
      </>
    );
  }
  renderWithQuery(<Page />);
  await screen.findByRole('table', { name: 'Year by year' });
  answer = false;
  // The same money over another period stays while the answer comes.
  await user.click(screen.getByRole('radio', { name: '1 year' }));
  expect(screen.getByRole('table', { name: 'Year by year' })).toBeInTheDocument();
  await user.click(screen.getByRole('radio', { name: 'Since start' }));
  await user.click(screen.getByRole('radio', { name: 'USD' }));
  expect(screen.queryByRole('table')).toBeNull();
  await user.click(screen.getByRole('radio', { name: 'ILS' }));
  expect(screen.getByRole('table', { name: 'Year by year' })).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Pension' }));
  expect(screen.queryByRole('table')).toBeNull();
});

test('a change in Settings › Tax asks again', async () => {
  const asked = stub();
  renderWithQuery(<DecisionsTab account={null} accounts={ACCOUNTS} />);
  await screen.findByRole('table', { name: 'Year by year' });
  act(() => {
    const { planner } = useSettingsStore.getState();
    useSettingsStore.setState({ planner: { ...planner, dividend_tax_pct: 30 } });
  });
  await waitFor(() => {
    expect(asked).toHaveLength(2);
  });
});

test('one account asks for itself and has no switch of the funds; an empty ledger says so', async () => {
  const asked = stub({ ...DATA, days: [], years: [], contributions: [] });
  renderWithQuery(<DecisionsTab account={7} accounts={ACCOUNTS} />);
  expect(await screen.findByText(/^Nothing to compare yet/)).toBeInTheDocument();
  expect(asked[0]).toContain('account_id=7');
  expect(screen.queryByRole('checkbox', { name: 'With the funds' })).toBeNull();
  expect(screen.queryByRole('table')).toBeNull();
});

describe('Where the value comes from (WV5)', () => {
  const section = () => screen.findByRole('region', { name: 'Where the value comes from' });

  test('goes from the money put in to the value, and to what a sale of everything leaves', async () => {
    stub();
    renderWithQuery(<DecisionsTab account={null} accounts={ACCOUNTS} />);
    const way = await section();
    expect(
      within(way).getByRole('img', {
        name: 'Put in ₪1,280.00, Prices +₪120.00, The dollar +₪25.00, Dividends, before tax +₪10.00, Fees −₪21.00, Tax paid −₪4.00, Value ₪1,410.00, Tax if all were sold today −₪30.00, Fees of that sale −₪2.00, Left after that sale ₪1,378.00',
      }),
    ).toBeInTheDocument();
    // Each row's amount is written beside it: there is nothing to hover to read the chart.
    expect(within(way).getByText('−₪21.00')).toBeInTheDocument();
    expect(way).toHaveTextContent('an estimate on top of this year’s sales, not tax advice');
  });

  test('ends at the value of one account, and says why', async () => {
    stub({ ...DATA, way: { ...(DATA.way as Way), sale_tax: null, sale_fees: null } });
    renderWithQuery(<DecisionsTab account={7} accounts={ACCOUNTS} />);
    const way = await section();
    expect(within(way).getByRole('img', { name: /Value ₪1,410\.00$/ })).toBeInTheDocument();
    expect(way).toHaveTextContent('the tax of one account depends on the losses of the others');
  });
});
