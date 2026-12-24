import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { LedgerGoals } from '../api/ledger.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { GoalsTab } from './GoalsTab.tsx';
import { goalIn } from './ledgerView.ts';

const OUTLOOK = {
  months: 120,
  first: '2000-01-01',
  past: 312,
  real: 0.052,
  cautious_real: 0.03,
  history: { reached: 0.71, low: 350_000, median: 610_000, high: 990_000, deposit: 2500 },
  cautious: { reached: 0.52, low: 280_000, median: 505_000, high: 800_000, deposit: 3100 },
};
const HOME: LedgerGoals['goals'][number] = {
  id: 1,
  name: 'Home',
  day: '2036-12-01',
  amount: 500_000,
  linked: true,
  deposit: 2000,
  accounts: [1],
  employer: false,
  value: 100_000,
  outlook: OUTLOOK,
  reason: null,
  warnings: ['Fund: A fund with no basket, so it stays at its value'],
};
const GONE = {
  ...HOME,
  id: 2,
  name: 'Car',
  linked: false,
  deposit: 0,
  outlook: null,
  reason: 'Its day has come: move it ahead to see its odds',
  warnings: [],
};
const DATA: LedgerGoals = {
  goals: [HOME, GONE],
  accounts: [
    { id: 1, name: 'Broker', value: 80_000, monthly: 1500.4 },
    { id: 2, name: 'Study', value: 20_000, monthly: 700 },
  ],
  employer: 40_000,
  income_known: true,
  warnings: ['Broker: in more than one goal, and counted whole in each'],
};

const WAY = {
  days: ['2026-12-01', '2031-12-01', '2036-12-01'],
  low: [95_000, 180_000, 350_000],
  median: [95_000, 260_000, 610_000],
  high: [95_000, 410_000, 990_000],
};
let ways: string[] = [];

beforeEach(() => {
  ways = [];
});

/** The routes, with every write sent. */
function stub(data: LedgerGoals, status = 204) {
  const sent: [string, string, unknown][] = [];
  const write = (url: URL, init?: RequestInit) => {
    const body = init?.body === undefined ? null : (JSON.parse(init.body as string) as unknown);
    sent.push([init?.method ?? 'GET', url.pathname, body]);
    return Promise.resolve(
      status === 204
        ? new Response(null, { status })
        : jsonResponse({ title: 'Refused', detail: 'A goal is at most 60 years ahead' }, status),
    );
  };
  stubApi({
    '/api/ledger/goals': (url, init) =>
      init?.method === 'POST' ? write(url, init) : Promise.resolve(jsonResponse(data)),
    '/api/ledger/goals/1': write,
    '/api/ledger/goals/1/path': (url) => {
      ways.push(url.search);
      const answer = Promise.resolve(jsonResponse(WAY));
      return url.search === '?cautious=true' ? new Promise(() => undefined) : answer;
    },
  });
  return sent;
}

test('a goal’s two odds, the deposit it needs and what they stand on (RM10)', async () => {
  stub(DATA);
  renderWithQuery(<GoalsTab />);
  const table = within(await screen.findByRole('table', { name: 'Odds of Home' }));
  expect(
    table.getByRole('columnheader', { name: 'Deposit for 80.00% odds, a month' }),
  ).toBeInTheDocument();
  expect(table.getByRole('row', { name: /^By history/ })).toHaveTextContent(
    'By history5.20%71.00%₪350,000.00₪610,000.00₪990,000.00₪2,500.00',
  );
  expect(table.getByRole('row', { name: /^Cautious/ })).toHaveTextContent(
    'Cautious3.00%52.00%₪280,000.00₪505,000.00₪800,000.00₪3,100.00',
  );
  const home = within(screen.getByRole('region', { name: 'Home' }));
  expect(
    home.getByText(
      'After tax, in today’s shekels. ₪100,000.00 serves it today, with ₪2,000.00 a month that rises with prices.',
    ),
  ).toBeInTheDocument();
  expect(home.getByText(/From 312 months since 01\/01\/2000/)).toHaveTextContent(
    /only 2\.60 separate spans/,
  );
  expect(home.getByText(/no basket/)).toBeInTheDocument();
  const car = within(screen.getByRole('region', { name: 'Car' }));
  expect(
    car.getByText('Not computed: Its day has come: move it ahead to see its odds'),
  ).toBeInTheDocument();
  expect(car.getByText('After tax. ₪100,000.00 serves it today.')).toBeInTheDocument();
  expect(car.queryByRole('table')).toBeNull();
  expect(screen.getByText(/in more than one goal/)).toBeInTheDocument();
  expect(screen.getByText(/with the surtax/)).toBeInTheDocument();
});

test('a past shorter than the way there is said to be a sketch (RM10)', async () => {
  stub({
    ...DATA,
    goals: [{ ...HOME, outlook: { ...OUTLOOK, past: 72 } }],
    income_known: false,
  });
  renderWithQuery(<GoalsTab />);
  expect(await screen.findByText(/less than the 120 months to the goal/)).toBeInTheDocument();
  expect(screen.getByText(/with no surtax: no yearly income is typed/)).toBeInTheDocument();
});

test('a goal is added, its deposit starting as the accounts’ own (RM10)', async () => {
  const user = userEvent.setup();
  const sent = stub({ ...DATA, goals: [] });
  renderWithQuery(<GoalsTab />);
  expect(await screen.findByText('No goals yet.')).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Add a goal' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Add a goal' }));
  await user.type(dialog.getByRole('textbox', { name: 'Name' }), 'Home');
  await user.type(dialog.getByRole('textbox', { name: 'By' }), '01/12/2036{Tab}');
  await user.type(dialog.getByRole('spinbutton', { name: 'Amount after tax (₪)' }), '500000');
  expect(dialog.getByRole('button', { name: 'Save goal' })).toBeDisabled(); // nothing serves it
  const deposit = dialog.getByRole('spinbutton', { name: 'Deposit a month (₪)' });
  await user.click(dialog.getByRole('checkbox', { name: 'Broker (₪80,000.00)' }));
  expect(deposit).toHaveValue(1500);
  await user.click(dialog.getByRole('checkbox', { name: 'Study (₪20,000.00)' }));
  expect(deposit).toHaveValue(2200);
  await user.click(dialog.getByRole('checkbox', { name: 'Study (₪20,000.00)' }));
  expect(dialog.getByRole('checkbox', { name: /^In today’s shekels/ })).toBeChecked();
  await user.click(dialog.getByRole('checkbox', { name: /^Employer’s shares, vested/ }));
  await user.click(dialog.getByRole('button', { name: 'Save goal' }));
  await waitFor(() => {
    expect(sent).toEqual([
      ['POST', '/api/ledger/goals', { ...goalIn(HOME), deposit: 1500, employer: true }],
    ]);
  });
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});

test('the way to a goal is computed when it is opened, by either average (RM11)', async () => {
  const user = userEvent.setup();
  stub(DATA);
  renderWithQuery(<GoalsTab />);
  const show = await screen.findByRole('button', { name: 'Show the way to Home' });
  expect(screen.queryByRole('button', { name: 'Show the way to Car' })).toBeNull(); // no odds
  expect(ways).toEqual([]);
  await user.click(show);
  const chart = await screen.findByRole('img', { name: /The way to Home, after tax/ });
  expect(chart).toHaveTextContent('The goal, ₪500,000.00');
  expect(chart).toHaveTextContent('01/12/2036: ₪610,000.00; ₪350,000.00 to ₪990,000.00');
  expect(ways).toEqual(['?cautious=false']);
  await user.click(screen.getByRole('radio', { name: 'Cautious' }));
  await waitFor(() => {
    expect(ways).toEqual(['?cautious=false', '?cautious=true']);
  });
  // While it is computed: never history's numbers under the cautious name (RM11's review).
  expect(screen.queryByRole('img', { name: /The way to Home/ })).toBeNull();
  await user.click(screen.getByRole('button', { name: 'Hide the way to Home' }));
  expect(screen.queryByRole('img', { name: /The way to Home/ })).toBeNull();
});

test('a refusal keeps the form (RM10)', async () => {
  const user = userEvent.setup();
  const sent = stub(DATA, 422);
  renderWithQuery(<GoalsTab />);
  await user.click(await screen.findByRole('button', { name: 'Edit Home' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Edit Home' }));
  const deposit = dialog.getByRole('spinbutton', { name: 'Deposit a month (₪)' });
  expect(deposit).toHaveValue(2000); // its own, not the accounts'
  await user.clear(deposit);
  await user.type(deposit, '2500');
  await user.click(dialog.getByRole('button', { name: 'Save goal' }));
  expect(await dialog.findByRole('alert')).toHaveTextContent('at most 60 years');
  expect(sent).toEqual([['PUT', '/api/ledger/goals/1', { ...goalIn(HOME), deposit: 2500 }]]);
});

test('a deleted goal comes back with Undo (RM10)', async () => {
  const user = userEvent.setup();
  const sent = stub(DATA);
  renderWithQuery(<GoalsTab />);
  await user.click(await screen.findByRole('button', { name: 'Delete Home' }));
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe('Deleted Home');
  });
  useUiStore.getState().toast?.action?.run();
  await waitFor(() => {
    expect(sent).toEqual([
      ['DELETE', '/api/ledger/goals/1', null],
      ['POST', '/api/ledger/goals', goalIn(HOME)],
    ]);
  });
});

test('an Undo that is refused says so, the row long gone from the screen (RM11)', async () => {
  const user = userEvent.setup();
  let left = DATA;
  stubApi({
    '/api/ledger/goals': (_url, init) =>
      Promise.resolve(
        init?.method === 'POST'
          ? jsonResponse({ title: 'Refused', detail: 'A goal stands on real accounts' }, 422)
          : jsonResponse(left),
      ),
    '/api/ledger/goals/1': () => {
      left = { ...DATA, goals: [GONE] };
      return Promise.resolve(new Response(null, { status: 204 }));
    },
  });
  useUiStore.setState({ toast: null });
  renderWithQuery(<GoalsTab />);
  await user.click(await screen.findByRole('button', { name: 'Delete Home' }));
  await waitFor(() => {
    expect(screen.queryByRole('button', { name: 'Delete Home' })).toBeNull();
    expect(useUiStore.getState().toast?.message).toBe('Deleted Home');
  });
  useUiStore.getState().toast?.action?.run();
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toMatch(/A goal stands on real accounts/);
  });
});
