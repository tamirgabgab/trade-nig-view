import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { sanitizePersisted, usePlannerStore } from '../store/plannerStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PlannerPortfolioStart } from './PlannerPortfolioStart.tsx';

const ACCOUNTS = [
  { id: 1, name: 'Broker', currency: 'ILS', kind: 'brokerage' },
  { id: 2, name: 'Fund', currency: 'ILS', kind: 'study_fund' },
  { id: 3, name: 'Model', currency: 'ILS', kind: 'model' },
];
const START = {
  accounts: [1],
  value: 123_456.7,
  cost_share_pct: 61.4,
  assets: [
    { symbol: 'SPY', weight: 66.666, currency: 'USD' },
    { symbol: 'TA35.TA', weight: 33.334, currency: 'ILS' },
  ],
  left_out: ['ZZZQ'],
  warnings: [],
};

/** The routes, with the account lists each start request asked for. */
function stub(answer: object = START): string[][] {
  const asked: string[][] = [];
  stubApi({
    '/api/ledger/accounts': { body: ACCOUNTS },
    '/api/ledger/start': (url) => {
      asked.push(url.searchParams.getAll('accounts'));
      return Promise.resolve(jsonResponse(answer));
    },
  });
  return asked;
}

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

test('a Market plan starts from the accounts that trade: the mix and one deposit (XY16)', async () => {
  const user = userEvent.setup();
  const asked = stub();
  // The plan's first day is its earliest, a series' start too.
  usePlannerStore.getState().update({
    deposits: [{ date: '2016-03-01', amount: 1, time: '' }],
    recurring: [{ start: '2014-05-02', amount: 1, everyMonths: 1, count: 3, indexed: false }],
  });
  const before = usePlannerStore.getState().form;
  renderWithQuery(<PlannerPortfolioStart target="market" />);
  await user.click(screen.getByRole('button', { name: 'Start from my portfolio' }));
  // The ones that trade are picked at first; a model portfolio is not an account to pick.
  await waitFor(() => {
    expect(screen.getByRole('checkbox', { name: 'Broker' })).toBeChecked();
  });
  expect(screen.getByRole('checkbox', { name: 'Fund' })).not.toBeChecked();
  expect(screen.queryByRole('checkbox', { name: 'Model' })).toBeNull();
  await user.click(screen.getByRole('checkbox', { name: 'Fund' }));
  await user.click(screen.getByRole('button', { name: 'Fill the plan' }));
  await waitFor(() => {
    expect(asked.at(-1)).toEqual(['1', '2']);
  });
  const { form } = usePlannerStore.getState();
  expect(form.assets).toEqual([
    { symbol: 'SPY', weight: 66.67, currency: 'USD', dividendYield: 0 },
    { symbol: 'TA35.TA', weight: 33.33, currency: 'ILS', dividendYield: 0 },
  ]);
  expect(form.deposits).toEqual([{ date: '2014-05-02', amount: 123_457, time: '' }]);
  expect(form.recurring).toEqual([]);
  const toast = useUiStore.getState().toast;
  expect(toast?.message).toContain('ZZZQ');
  expect(screen.queryByRole('dialog')).toBeNull();
  // Undo puts the mix and the deposits back.
  act(() => {
    toast?.action?.run();
  });
  const back = usePlannerStore.getState().form;
  expect([back.assets, back.deposits, back.recurring]).toEqual([
    before.assets,
    before.deposits,
    before.recurring,
  ]);
});

test('a Withdraw plan takes the value as its capital and the lots’ cost share (XY16)', async () => {
  const user = userEvent.setup();
  stub();
  usePlannerStore
    .getState()
    .setWithdraw({ source: 'plan', capital: 5, costShare: 5, bought: '2010-01-04' });
  renderWithQuery(<PlannerPortfolioStart target="withdraw" />);
  await user.click(screen.getByRole('button', { name: 'Start from my portfolio' }));
  await waitFor(() => {
    expect(screen.getByRole('checkbox', { name: 'Broker' })).toBeChecked();
  });
  await user.click(screen.getByRole('button', { name: 'Fill the plan' }));
  await waitFor(() => {
    expect(usePlannerStore.getState().withdraw.capital).toBe(123_457);
  });
  const { withdraw, form } = usePlannerStore.getState();
  // The day another capital was bought does not stay with the new one.
  expect([withdraw.source, withdraw.costShare, withdraw.bought]).toEqual(['capital', 61.4, '']);
  expect(form.assets.map((a) => a.symbol)).toEqual(['SPY', 'TA35.TA']);
});

test('accounts with no symbol with bars fill nothing and say why (XY16)', async () => {
  const user = userEvent.setup();
  stub({ ...START, assets: [] });
  const before = usePlannerStore.getState().form;
  renderWithQuery(<PlannerPortfolioStart target="market" />);
  await user.click(screen.getByRole('button', { name: 'Start from my portfolio' }));
  await waitFor(() => {
    expect(screen.getByRole('checkbox', { name: 'Broker' })).toBeChecked();
  });
  await user.click(screen.getByRole('button', { name: 'Fill the plan' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('None of these accounts');
  expect(usePlannerStore.getState().form).toBe(before);
});

test('a mix the plan would refuse is cut, and a plan with no first day is not filled (XY16)', async () => {
  const user = userEvent.setup();
  const assets = [
    ...Array.from({ length: 61 }, (_, i) => ({
      symbol: `S${String(i)}`,
      weight: 100 / 61,
      currency: 'USD',
    })),
    { symbol: 'TINY', weight: 0.001, currency: 'USD' },
  ];
  stub({ ...START, assets, left_out: [] });
  renderWithQuery(<PlannerPortfolioStart target="market" />);
  await user.click(screen.getByRole('button', { name: 'Start from my portfolio' }));
  await waitFor(() => {
    expect(screen.getByRole('checkbox', { name: 'Broker' })).toBeChecked();
  });
  // No dated deposit and no series: nothing to put the value on.
  usePlannerStore.getState().update({ deposits: [], recurring: [] });
  await user.click(screen.getByRole('button', { name: 'Fill the plan' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('first deposit day');
  usePlannerStore.getState().update({ deposits: [{ date: '2016-03-01', amount: 1, time: '' }] });
  await user.click(screen.getByRole('button', { name: 'Fill the plan' }));
  await waitFor(() => {
    expect(usePlannerStore.getState().form.assets).toHaveLength(60);
  });
  expect(usePlannerStore.getState().form.assets.every((a) => a.weight > 0)).toBe(true);
  expect(useUiStore.getState().toast?.message).toContain('2 smallest holdings');
});
