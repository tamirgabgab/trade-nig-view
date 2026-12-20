import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { TRACKED_KEY, type TrackedPlan, type TrackedToday } from '../api/planner.ts';
import { DEFAULT_FORM, DEFAULT_WITHDRAW } from '../store/plannerStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PlannerTrack } from './PlannerTrack.tsx';
import { PlannerTrackButton } from './PlannerTrackButton.tsx';
import { toWithdrawSimulate } from './withdraw.ts';

const MONTHS = 24;
const DAYS = Array.from(
  { length: MONTHS + 1 },
  (_, k) => `${String(2020 + Math.floor(k / 12))}-${String((k % 12) + 1).padStart(2, '0')}-15`,
);
const band = (level: number) => DAYS.map((_, k) => level - 1000 * k);
const PLAN = {
  name: 'Plan',
  revision: 2,
  saved_at: '2026-12-20T10:00:00+00:00',
  start: '2020-01-15',
  months: MONTHS,
  entries: 1,
  plan: {},
  survival: 0.9,
  days: DAYS,
  bands: {
    p5: band(800_000),
    p25: band(900_000),
    p50: band(1_000_000),
    p75: band(1_100_000),
    p95: band(1_200_000),
  },
  balances: [{ month: 3, day: '2020-04-15', balance: 990_000, source: 'typed', percentile: 42.4 }],
} as unknown as TrackedPlan;
const TODAY: TrackedToday = {
  warnings: [],
  assumptions: ['The plan’s rule is assumed kept'],
  month: 3,
  day: '2020-04-15',
  percentile: 42.4,
  survival_then: 0.9,
  survival_now: 0.85,
  months_left: 21,
  rule: { net: 4000, due: 0, rate: 0.075, rails: [0.048, 0.072], decides: '2021-02-15' },
};

/** The routes, with every write's method, path and body. */
function stub(plans = [PLAN]): { method: string; path: string; body: unknown }[] {
  const sent: { method: string; path: string; body: unknown }[] = [];
  const write = (url: URL, init?: RequestInit) => {
    const body: unknown = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
    sent.push({ method: init?.method ?? 'GET', path: `${url.pathname}${url.search}`, body });
    return jsonResponse(PLAN);
  };
  stubApi({
    '/api/planner/tracked': { body: { plans } },
    '/api/planner/tracked/Plan': { body: PLAN },
    '/api/planner/tracked/Plan/today': { body: TODAY },
    '/api/planner/tracked/Plan/balances/5': write,
    '/api/planner/tracked/Plan/balances/3': write,
    '/api/ledger/accounts': {
      body: [
        { id: 1, name: 'Broker', currency: 'ILS', kind: 'brokerage' },
        { id: 3, name: 'Model', currency: 'ILS', kind: 'model' },
      ],
    },
    '/api/ledger/performance': (url) => {
      sent.push({ method: 'GET', path: `${url.pathname}${url.search}`, body: null });
      return jsonResponse({
        days: ['2020-06-10', '2020-06-14', '2020-06-16'],
        value: [700_000, 712_345.678, 720_000],
      });
    },
  });
  return sent;
}

/** The Month field set to `month`. */
async function pickMonth(user: ReturnType<typeof userEvent.setup>, month: number) {
  const field = await screen.findByRole('spinbutton', { name: 'Month' });
  await user.clear(field);
  await user.type(field, String(month));
}

test('no plan tracked yet: the guide leads to the Withdraw tab', async () => {
  const user = userEvent.setup();
  stub([]);
  renderWithQuery(<PlannerTrack hidden={false} />);
  await user.click(await screen.findByRole('button', { name: 'Go to Withdraw' }));
  expect(useUiStore.getState().pageTabs.planner).toBe('withdraw');
});

test('a plan against its balances: where it stands, the odds from today and the rule now', async () => {
  stub();
  renderWithQuery(<PlannerTrack hidden={false} />);
  expect(
    await screen.findByText(/month 3 of 24, the balance is at percentile 42 of the saved fan/),
  ).toBeVisible();
  expect(
    screen.getByText(/lasts in 85\.00% of its worlds, against 90\.00% at the save/),
  ).toBeVisible();
  const card = (label: string) => screen.getByText(label).closest('div') as HTMLElement;
  expect(within(card('Percentile today')).getByText('42')).toBeVisible();
  expect(within(card('Withdrawal rate now')).getByText('7.50%')).toBeVisible();
  expect(within(card('Withdrawal rate now')).getByText('Above the upper rail')).toBeVisible();
  expect(within(card('Months left')).getByText('21')).toBeVisible();
  expect(within(card('Next decision')).getByText('15/02/2021')).toBeVisible();
  const table = screen.getByRole('table', { name: 'The balances put down' });
  expect(within(table).getByText('₪990,000.00')).toBeVisible();
  expect(within(table).getByText('Typed')).toBeVisible();
  // A model portfolio is not an account to read a balance from.
  expect(screen.getByRole('option', { name: 'Broker' })).toBeInTheDocument();
  expect(screen.queryByRole('option', { name: 'Model' })).toBeNull();
});

test('a typed balance is saved for its month with the revision read', async () => {
  const user = userEvent.setup();
  const sent = stub();
  renderWithQuery(<PlannerTrack hidden={false} />);
  await pickMonth(user, 5);
  expect(screen.getByText(/On 15\/06\/2020/)).toBeVisible();
  const save = screen.getByRole('button', { name: 'Save balance' });
  // Nothing typed or read for the month yet: nothing to save.
  expect(save).toBeDisabled();
  const balance = screen.getByRole('spinbutton', { name: 'Balance ₪' });
  await user.clear(balance);
  await user.type(balance, '950000');
  await user.click(save);
  await waitFor(() => {
    expect(sent).toContainEqual({
      method: 'PUT',
      path: '/api/planner/tracked/Plan/balances/5',
      body: { revision: 2, balance: 950_000, source: 'typed' },
    });
  });
});

test('the portfolio’s value on the last day on or before the month’s date', async () => {
  const user = userEvent.setup();
  const sent = stub();
  renderWithQuery(<PlannerTrack hidden={false} />);
  await pickMonth(user, 5);
  await user.selectOptions(screen.getByRole('combobox', { name: 'Accounts to read' }), 'Broker');
  await user.click(screen.getByRole('button', { name: 'Read from my portfolio' }));
  await waitFor(() => {
    expect(screen.getByRole('spinbutton', { name: 'Balance ₪' })).toHaveValue(712_345.68);
  });
  expect(sent.at(-1)?.path).toBe('/api/ledger/performance?currency=ILS&benchmark=&account_id=1');
  await user.click(screen.getByRole('button', { name: 'Save balance' }));
  await waitFor(() => {
    expect(sent.at(-1)).toEqual({
      method: 'PUT',
      path: '/api/planner/tracked/Plan/balances/5',
      body: { revision: 2, balance: 712_345.68, source: 'portfolio' },
    });
  });
});

test('a month before the portfolio’s first day is not read', async () => {
  const user = userEvent.setup();
  stub();
  renderWithQuery(<PlannerTrack hidden={false} />);
  await pickMonth(user, 2);
  await user.click(screen.getByRole('button', { name: 'Read from my portfolio' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'The portfolio starts on 10/06/2020, after 15/03/2020.',
  );
  expect(screen.getByRole('button', { name: 'Save balance' })).toBeDisabled();
});

test('a balance put down is deleted with the revision read', async () => {
  const user = userEvent.setup();
  const sent = stub();
  renderWithQuery(<PlannerTrack hidden={false} />);
  await user.click(await screen.findByRole('button', { name: 'Delete month 3' }));
  await waitFor(() => {
    expect(sent).toContainEqual({
      method: 'DELETE',
      path: '/api/planner/tracked/Plan/balances/3?revision=2',
      body: null,
    });
  });
});

test('a plan tracked since comes on screen with its own month and nothing typed', async () => {
  const user = userEvent.setup();
  const newer = { ...PLAN, name: 'Newer', months: 12, days: DAYS.slice(0, 13), balances: [] };
  let plans = [PLAN];
  stubApi({
    '/api/planner/tracked': () => jsonResponse({ plans }),
    '/api/planner/tracked/Plan': { body: PLAN },
    '/api/planner/tracked/Plan/today': { body: TODAY },
    '/api/planner/tracked/Newer': { body: newer },
    '/api/planner/tracked/Newer/today': { body: { ...TODAY, month: 0, percentile: null } },
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <PlannerTrack hidden={false} />
    </QueryClientProvider>,
  );
  await pickMonth(user, 20);
  const balance = screen.getByRole('spinbutton', { name: 'Balance ₪' });
  await user.clear(balance);
  await user.type(balance, '950000');
  plans = [newer, PLAN];
  await act(() => client.invalidateQueries({ queryKey: TRACKED_KEY, exact: true }));
  expect(await screen.findByText(/Saved 20\/12\/2026: 12 months/)).toBeVisible();
  // Its last month whose date has passed, not month 20 of the other plan.
  expect(screen.getByRole('spinbutton', { name: 'Month' })).toHaveValue(12);
  expect(screen.getByRole('button', { name: 'Save balance' })).toBeDisabled();
});

describe('Track this plan', () => {
  const request = toWithdrawSimulate(
    { ...DEFAULT_WITHDRAW, source: 'capital', start: '2026-01-15' },
    DEFAULT_FORM,
  );

  test('names the plan, saves it with its request and opens the Track tab', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/tracked': { body: { plans: [] } },
      '/api/planner/tracked/Mine': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return jsonResponse({ ...PLAN, name: 'Mine' }, 201);
      },
    });
    renderWithQuery(<PlannerTrackButton request={request} disabled={false} />);
    await user.click(screen.getByRole('button', { name: 'Track this plan' }));
    const name = screen.getByRole('textbox', { name: 'Name' });
    expect(name).toHaveValue('Plan from 2026-01-15');
    await user.clear(name);
    await user.type(name, 'Mine');
    await user.click(screen.getByRole('button', { name: 'Track plan' }));
    await waitFor(() => {
      expect(useUiStore.getState().pageTabs.planner).toBe('track');
    });
    expect(sent).toEqual([{ plan: request }]);
    expect(useUiStore.getState().toast?.message).toContain('Tracking Mine');
  });

  test('a name taken asks for another', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/tracked/Plan%20from%202026-01-15': {
        status: 409,
        body: { title: 'Conflict', status: 409, detail: 'Saved meanwhile', code: 'conflict' },
      },
    });
    renderWithQuery(<PlannerTrackButton request={request} disabled={false} />);
    await user.click(screen.getByRole('button', { name: 'Track this plan' }));
    await user.click(screen.getByRole('button', { name: 'Track plan' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'A tracked plan is already named Plan from 2026-01-15: choose another name.',
    );
  });

  test('a plan that cannot be tracked says why', () => {
    stubApi({});
    renderWithQuery(
      <PlannerTrackButton
        request={{ ...request, home: request.home ?? {} } as typeof request}
        disabled={false}
      />,
    );
    const button = screen.getByRole('button', { name: 'Track this plan' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute(
      'title',
      'A plan with an apartment cannot be tracked: one account only.',
    );
  });
});
