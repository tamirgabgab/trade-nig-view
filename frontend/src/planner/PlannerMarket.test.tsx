import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { EQUITY_DEFAULTS, useEquityStore } from '../store/equityStore.ts';
import { usePlannerBaselineStore } from '../store/plannerBaselineStore.ts';
import { sanitizePersisted, usePlannerStore } from '../store/plannerStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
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
  vehicles: [],
  path: [{ date: '2025-01-02', value: 432_671.45, deposited: 188_500, real: 338_002.31 }],
  warnings: [],
  assumptions: [],
  equity_deposits: [],
};

const problem = (detail: string, extra: object = {}) =>
  jsonResponse(
    { status: 422, title: 'Unprocessable Content', detail, code: 'invalid_plan', ...extra },
    422,
  );

beforeEach(() => {
  usePlannerBaselineStore.setState({ kept: {} });
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});

describe('PlannerMarket', () => {
  it('resets the inputs with an Undo that puts them back (UX7)', async () => {
    const user = userEvent.setup();
    usePlannerStore.getState().update({ end: '2031-01-01' });
    renderWithQuery(<PlannerMarket hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Reset inputs' }));
    expect(usePlannerStore.getState().form.end).not.toBe('2031-01-01');
    const toast = useUiStore.getState().toast;
    expect([toast?.message, toast?.action?.label]).toEqual(['Inputs reset', 'Undo']);
    act(() => {
      toast?.action?.run();
    });
    expect(usePlannerStore.getState().form.end).toBe('2031-01-01');
  });

  it('adds the Equity tab’s sales as deposits on request, and lists them (ES5)', async () => {
    const user = userEvent.setup();
    let sent: Record<string, unknown> = {};
    const equity = [{ date: '2022-07-01', amount: 12_345, kind: 'sold' }];
    stubApi({
      '/api/planner/market': (_url, init) => {
        sent = JSON.parse(init?.body as string) as Record<string, unknown>;
        return jsonResponse({ ...RESULT, equity_deposits: sent['equity'] === null ? [] : equity });
      },
    });
    useEquityStore.setState({ ...EQUITY_DEFAULTS, espp: 'AAPL', salary: 40_000 });
    renderWithQuery(<PlannerMarket hidden={false} />);
    const box = screen.getByRole('checkbox', { name: 'Add the Equity tab’s sales as deposits' });
    await user.click(box);
    expect(screen.getByText(/listed under the results/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Run with these inputs' }));
    const table = await screen.findByRole('table', { name: 'Deposits from the Equity tab' });
    expect(table).toHaveTextContent('01/07/2022A lot sold by its rule₪12,345.00');
    expect(sent['equity']).toMatchObject({ espp: { symbol: 'AAPL' }, salary: 40_000 });
    // Off: no plan sent, and no rows.
    await user.click(box);
    useEquityStore.setState({ ...EQUITY_DEFAULTS });
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await waitFor(() => {
      expect(sent['equity']).toBeNull();
    });
  });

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
    expect(within(costs).getByText('Capital-gains tax').nextSibling).toHaveTextContent(
      '₪61,042.86',
    );
    for (const label of ['Deposited', 'Net gain', 'Yearly return, gross', 'Net value, real']) {
      expect(screen.getByText(label, { selector: 'dt' })).toBeInTheDocument();
    }
  });

  it('marks results of other inputs, until the value is back or it is run again (UI1)', async () => {
    const user = userEvent.setup();
    const amounts: number[] = [];
    stubApi({
      '/api/planner/market': (_url, init) => {
        const sent = JSON.parse(init?.body as string) as { deposits: { amount: number }[] };
        amounts.push(sent.deposits[0]?.amount ?? 0);
        return jsonResponse(RESULT);
      },
    });
    renderWithQuery(<PlannerMarket hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run with these inputs' }));
    const lead = await screen.findByText('Net value on 02/01/2025');
    const stale = 'The inputs changed since this run.';
    expect(screen.queryByText(stale)).toBeNull();
    const amount = screen.getByLabelText('Deposit amount 1');
    const type = async (value: string) => {
      await user.clear(amount);
      await user.type(amount, value);
    };

    await type('20000');
    await user.tab();
    expect(screen.getByText(stale)).toBeVisible();
    expect(lead.closest('[data-stale]')).not.toBeNull();
    // The value that ran, back: these are its results again.
    await type('10000');
    await user.tab();
    expect(screen.queryByText(stale)).toBeNull();
    expect(lead.closest('[data-stale]')).toBeNull();

    await type('20000');
    await user.tab();
    await user.click(screen.getByRole('button', { name: 'Run again' }));
    await waitFor(() => {
      expect(screen.queryByText(stale)).toBeNull();
    });
    // The button went with the line: the keyboard is on the results, not lost.
    expect(document.activeElement).toContainElement(screen.getByText('Net value on 02/01/2025'));
    // A setting the request reads marks them too.
    const { planner } = useSettingsStore.getState();
    act(() => {
      useSettingsStore.setState({
        planner: { ...planner, losses: { ...planner.losses, set_off: !planner.losses.set_off } },
      });
    });
    expect(screen.getByText(stale)).toBeVisible();
    act(() => {
      useSettingsStore.setState({ planner });
    });
    // Ctrl+Enter while typing takes the value and runs, once.
    await type('30000');
    await user.keyboard('{Control>}{Enter}{/Control}');
    await waitFor(() => {
      expect(amounts).toEqual([10_000, 20_000, 30_000]);
    });
  });

  it('sets the headline against the previous run, or the kept baseline (UI1)', async () => {
    const user = userEvent.setup();
    // 100,000 more, and one point a year more, for each 10,000 above the first deposit's.
    stubApi({
      '/api/planner/market': (_url, init) => {
        const sent = JSON.parse(init?.body as string) as { deposits: { amount: number }[] };
        const step = (sent.deposits[0]?.amount ?? 0) / 10_000 - 1;
        return jsonResponse({
          ...RESULT,
          summary: {
            ...SUMMARY,
            net_value: SUMMARY.net_value + 100_000 * step,
            xirr_net: SUMMARY.xirr_net + 0.01 * step,
          },
        });
      },
    });
    renderWithQuery(<PlannerMarket hidden={false} />);
    const amount = screen.getByLabelText('Deposit amount 1');
    const run = async (value: string, text: string) => {
      await user.clear(amount);
      await user.type(amount, `${value}{Control>}{Enter}{/Control}`);
      await screen.findByText(text);
    };
    const number = (label: string) => screen.getByText(label).closest('div');
    const NET = 'Net value on 02/01/2025';

    await run('10000', '₪371,628.59');
    expect(number(NET)).toHaveTextContent(`${NET}₪371,628.59`);
    expect(screen.queryByText(/^Under each number/)).toBeNull();
    await run('20000', '₪471,628.59');
    expect(number(NET)).toHaveTextContent('+₪100,000.00');
    expect(number('Yearly return, net')).toHaveTextContent('+1.00 points');
    expect(screen.getByText(/difference from the previous run/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Keep as baseline' }));
    expect(screen.getByText(/^This run is the baseline, kept on /)).toBeVisible();
    expect(number(NET)).not.toHaveTextContent('+');
    await run('50000', '₪771,628.59');
    await run('40000', '₪671,628.59');
    // Two steps above the baseline, not one below the run before.
    expect(number(NET)).toHaveTextContent('+₪200,000.00');
    expect(screen.getByText(/difference from the baseline kept on/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Clear baseline' }));
    expect(number(NET)).toHaveTextContent('−₪100,000.00');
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
    expect(within(table).getByText('₪150.00')).toBeInTheDocument();
    const deposits = screen.getByRole('table', { name: 'Deposits' });
    expect(within(deposits).queryByRole('columnheader', { name: 'Tax' })).not.toBeInTheDocument();
    expect(sent).toMatchObject({
      taxes: { timing: 'yearly', rebalance: true, base: 'law', shield: false },
      assets: [{ withheld_abroad_pct: 25 }],
    });
  });

  it('puts the deposits in a study fund and a provident fund on request, and sends their terms', async () => {
    const user = userEvent.setup();
    let sent: Record<string, unknown> | null = null;
    const fund = {
      deposited: 188_500,
      above: 40_000,
      value: 440_000,
      tax: 12_000,
      fees: 9_000,
      xirr_net: 0.13,
    };
    const vehicles = [
      {
        ...fund,
        kind: 'study_fund',
        net_value: 428_000,
        annuity_value: null,
        locked_until: '2026-02-01',
      },
      {
        ...fund,
        kind: 'provident_fund',
        net_value: 360_000,
        annuity_value: 380_000,
        locked_until: null,
      },
    ];
    stubApi({
      '/api/planner/market': (_url, init) => {
        sent = JSON.parse(init?.body as string) as Record<string, unknown>;
        return jsonResponse({ ...RESULT, vehicles: sent['vehicles'] === null ? [] : vehicles });
      },
    });
    renderWithQuery(<PlannerMarket hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByText('Net value on 02/01/2025');
    expect(sent).toMatchObject({ vehicles: null });
    expect(screen.queryByRole('table', { name: 'Savings vehicles' })).not.toBeInTheDocument();

    await user.click(
      screen.getByRole('checkbox', { name: 'Compare with a study fund and a provident fund' }),
    );
    const ceiling = screen.getByRole('spinbutton', { name: 'Study fund Ceiling ₪ a year (2026)' });
    expect(ceiling).toHaveValue(18_854);
    await user.clear(ceiling);
    await user.type(ceiling, '20000');
    await user.click(screen.getByRole('button', { name: 'Run' }));

    const table = await screen.findByRole('table', { name: 'Savings vehicles' });
    const rows = within(table).getAllByRole('row');
    expect(rows.map((row) => row.firstElementChild?.textContent)).toEqual([
      'Where',
      'Market account',
      'Study fund (locked until 01/02/2026)',
      'Provident fund, as a lump sum',
      'Provident fund, as an annuity (no tax on the fund)',
    ]);
    // The study fund ends ₪56,371 above the account's ₪371,629.
    expect(rows[2]).toHaveTextContent('+₪56,371.41');
    expect(sent).toMatchObject({
      vehicles: {
        study_fund: { ceiling: 20_000, management_pct: 0.55, gains_pct: 25 },
        provident_fund: { ceiling: 81_711, management_pct: 0.64 },
      },
    });
  });

  it('buys the deposits by a rule on request and sets it beside plain deposits (TY4)', async () => {
    const user = userEvent.setup();
    let sent: Record<string, unknown> = {};
    const side = {
      deposited: 188_500,
      taken: 0,
      largest: 1500,
      net_value: 380_000,
      xirr_net: 0.126,
    };
    const rule = {
      kind: 'value_averaging',
      rule: { ...side, taken: 12_000, largest: 4500, net_value: 390_000 },
      plain: side,
      decided: 119,
      cash: 0,
      interest: 0,
      interest_tax: 0,
      bought: 0,
      sales: [{ date: '2022-03-31', amount: 12_000 }],
    };
    stubApi({
      '/api/planner/market': (_url, init) => {
        sent = JSON.parse(init?.body as string) as Record<string, unknown>;
        return jsonResponse({
          ...RESULT,
          deposit_rule: sent['deposit_rule'] === null ? null : rule,
        });
      },
    });
    renderWithQuery(<PlannerMarket hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByText('Net value on 02/01/2025');
    expect(sent).toMatchObject({ deposit_rule: null, glide: null });
    expect(screen.queryByRole('table', { name: 'Deposit rule' })).not.toBeInTheDocument();

    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Each deposit is bought' }),
      'value_averaging',
    );
    // Selling above the path waits for the tax by year.
    expect(screen.getByRole('checkbox', { name: /Sell above the path/ })).toBeDisabled();
    await user.click(
      screen.getByRole('checkbox', { name: 'Glide to other weights by the sale day' }),
    );
    const weight = screen.getByRole('spinbutton', { name: 'SPY weight on the sale day' });
    await user.clear(weight);
    await user.type(weight, '40');
    await user.click(screen.getByRole('button', { name: 'Run' }));

    const table = await screen.findByRole('table', { name: 'Deposit rule' });
    const rows = within(table).getAllByRole('row');
    expect(rows.map((row) => row.textContent)).toEqual([
      'Value averagingEqual deposits',
      'Deposited₪188,500.00₪188,500.00',
      'Largest deposit₪4,500.00₪1,500.00',
      'Sold above the path₪12,000.00₪0.00',
      'Net value₪390,000.00₪380,000.00',
      'Yearly return, net12.60%12.60%',
    ]);
    expect(screen.getByRole('table', { name: 'Sold above the path' })).toHaveTextContent(
      '31/03/2022₪12,000.00',
    );
    expect(sent).toMatchObject({
      deposit_rule: { kind: 'value_averaging', sell: false },
      glide: { weights: [40], steps: false },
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
