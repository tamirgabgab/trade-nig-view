import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { sanitizePersisted, usePlannerStore } from '../store/plannerStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PlannerMarket } from './PlannerMarket.tsx';

const SUMMARY = {
  deposited: 188_500,
  value: 432_671.45,
  proceeds: 432_671.45,
  gross_gain: 244_171.45,
  taxable_gain: 244_171.45,
  tax: 61_042.86,
  net_value: 371_628.59,
  net_gain: 183_128.59,
  deposit_fees: 0,
  commissions: 0,
  account_fees: 0,
  dividend_tax: 0,
  foreign_tax: 0,
  xirr_gross: 0.1514,
  xirr_net: 0.1244,
  net_value_real: 290_315.66,
  xirr_net_real: 0.0969,
  inflation_yearly: 0.025,
};
const RESULT = {
  assets: [],
  earliest_start: '2001-12-24',
  fx_market_from: null,
  summary: SUMMARY,
  deposits: [],
  years: [],
  path: [{ date: '2025-01-02', value: 432_671.45, deposited: 188_500 }],
  warnings: [],
};

const problem = (detail: string, extra: object = {}) =>
  jsonResponse(
    { status: 422, title: 'Unprocessable Content', detail, code: 'invalid_plan', ...extra },
    422,
  );

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

describe('PlannerMarket', () => {
  it('guides before a run, then leads with the net value on the sale day', async () => {
    const user = userEvent.setup();
    stubApi({ '/api/planner/market': () => jsonResponse(RESULT) });
    renderWithQuery(<PlannerMarket hidden={false} />);
    const guide = screen.getByRole('region', { name: 'What this tab answers' });
    expect(within(guide).getAllByRole('listitem')).toHaveLength(3);
    await user.click(within(guide).getByRole('button', { name: 'Run with these inputs' }));

    expect(await screen.findByText('Net value on 02/01/2025')).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'What this tab answers' })).not.toBeInTheDocument();
    // Every number the cards showed is still there, in its group.
    const costs = screen.getByRole('heading', { name: 'Costs' }).parentElement;
    if (costs === null) throw new Error('no Costs group');
    expect(within(costs).getByText('Capital-gains tax').nextSibling).toHaveTextContent('₪61,043');
    for (const label of ['Deposited', 'Net gain', 'Yearly return, gross', 'Net value, real']) {
      expect(screen.getByText(label, { selector: 'dt' })).toBeInTheDocument();
    }
  });

  it('taxes every year on request: a row a year, and the deposits without a tax of their own', async () => {
    const user = userEvent.setup();
    let sent: unknown = null;
    const year = {
      year: 2024,
      gains: 1_000,
      losses: -400,
      dividends: 0,
      dividend_tax: 0,
      foreign_tax: 0,
      set_off: 0,
      against_dividends: 0,
      refund: 0,
      taxable: 600,
      tax: 150,
      carried: 0,
      unpaid: 0,
    };
    const deposit = {
      date: '2024-01-02',
      amount: 10_000,
      value: 11_000,
      proceeds: 11_000,
      gross_gain: 1_000,
      tax: 0,
      net_gain: 1_000,
      lots: [],
    };
    stubApi({
      '/api/planner/market': (_url, init) => {
        sent = JSON.parse(init?.body as string);
        return jsonResponse({ ...RESULT, deposits: [deposit], years: [year] });
      },
    });
    renderWithQuery(<PlannerMarket hidden={false} />);
    const rebalance = screen.getByRole('checkbox', {
      name: /^Rebalance to the weights every year/,
    });
    expect(rebalance).toBeDisabled();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Tax timing' }), 'yearly');
    await user.click(rebalance);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Taxed on' }), 'law');
    await user.type(screen.getByRole('spinbutton', { name: 'Withheld abroad 1' }), '25');
    await user.click(screen.getByRole('button', { name: 'Run' }));

    const table = await screen.findByRole('table', { name: 'Tax by year' });
    expect(within(table).getByText('2024')).toBeInTheDocument();
    expect(within(table).getByText('₪150')).toBeInTheDocument();
    const deposits = screen.getByRole('table', { name: 'Deposits' });
    expect(within(deposits).queryByRole('columnheader', { name: 'Tax' })).not.toBeInTheDocument();
    expect(sent).toMatchObject({
      taxes: { timing: 'yearly', rebalance: true, base: 'law', shield: false },
      assets: [{ withheld_abroad_pct: 25 }],
    });
  });

  it('shows a date error under its field, and the fix moves the dates without running', async () => {
    const user = userEvent.setup();
    let runs = 0;
    stubApi({
      '/api/planner/market': () => {
        runs += 1;
        return problem('SPY has no data before 1993-01-29: start the plan later', {
          field: 'deposits',
          fix: '1993-01-29',
        });
      },
    });
    usePlannerStore.getState().update({
      deposits: [{ date: '1990-01-02', amount: 10_000, time: '' }],
      recurring: [{ start: '1992-07-01', amount: 1500, everyMonths: 1, count: 12, indexed: false }],
    });
    renderWithQuery(<PlannerMarket hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));

    const field = screen.getByRole('textbox', { name: 'Deposit date 1' });
    await vi.waitFor(() => {
      expect(field).toHaveAttribute('aria-invalid', 'true');
    });
    expect(field).toHaveAccessibleDescription(/SPY has no data before 29\/01\/1993/);
    // The result side leads to it, and its guide stays.
    expect(screen.getByText(/One input stops the run: the first deposit’s date/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Go to the field' }));
    expect(field).toHaveFocus();

    await user.click(screen.getByRole('button', { name: 'Start on 29/01/1993' }));
    const { deposits, recurring } = usePlannerStore.getState().form;
    expect([deposits[0]?.date, recurring[0]?.start]).toEqual(['1993-01-29', '1993-01-29']);
    // The series' seven payments before the fix are dropped, so it still ends by June 1993.
    expect(recurring[0]?.count).toBe(5);
    expect(runs).toBe(1);
    expect(field).not.toHaveAttribute('aria-invalid');
    expect(screen.queryByText(/One input stops the run/)).not.toBeInTheDocument();
  });

  it('moves the sale to the date offered, and keeps an error about no input on the result side', async () => {
    const user = userEvent.setup();
    let late = true;
    stubApi({
      '/api/planner/market': () =>
        late
          ? problem('SPY has no data after 2026-11-20: end the plan by then', {
              field: 'sell',
              fix: '2026-11-20',
            })
          : problem('Every deposit must be positive'),
    });
    renderWithQuery(<PlannerMarket hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await user.click(await screen.findByRole('button', { name: 'Sell on 20/11/2026' }));
    expect(usePlannerStore.getState().form.end).toBe('2026-11-20');

    late = false;
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Every deposit must be positive');
    expect(screen.queryByRole('button', { name: 'Go to the field' })).not.toBeInTheDocument();
    // An edit clears it: it was about the inputs as they were.
    usePlannerStore.getState().update({ end: '2024-01-02' });
    await vi.waitFor(() => {
      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    });
  });
});
