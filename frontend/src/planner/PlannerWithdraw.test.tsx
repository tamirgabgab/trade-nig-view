import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { readSame, sanitizePersisted, usePlannerStore } from '../store/plannerStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import {
  WITHDRAW_HOME_RESULT,
  WITHDRAW_LOTS_RESULT,
  WITHDRAW_MANY_RESULT,
  WITHDRAW_RESULT,
  WITHDRAW_RETIRE_RESULT,
  WITHDRAW_SOLD_RESULT,
} from '../test/plannerWithdrawBody.ts';
import { jobRoutes, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PAGE_PREFIX, useUiStore } from '../store/uiStore.ts';
import { PlannerPage } from './PlannerPage.tsx';
import { PlannerWithdraw } from './PlannerWithdraw.tsx';

beforeEach(() => {
  usePlannerStore.setState({ ...sanitizePersisted(null) });
});
afterEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

const body = (init: RequestInit | undefined): unknown =>
  JSON.parse(typeof init?.body === 'string' ? init.body : '{}');
const card = (label: string) => screen.getByText(label, { selector: 'dt' }).parentElement;
/** A folded section of the form: its summary's title. */
const fold = (title: string) => screen.getByText(title, { selector: 'summary > :first-child' });

function stub(result: unknown = WITHDRAW_RESULT) {
  const sent: unknown[] = [];
  stubApi({
    '/api/planner/withdraw': (_url, init) => {
      sent.push(body(init));
      return jsonResponse(result);
    },
  });
  return sent;
}

describe('PlannerWithdraw', () => {
  it('runs a fixed amount and leads with when the money ends', async () => {
    const user = userEvent.setup();
    const sent = stub();
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    // The mix it will run, and whose it is.
    expect(screen.getByText(/^Runs the Market tab’s mix: SPY 100%/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Run' }));

    expect(
      await screen.findByRole('heading', { name: 'Withdrawals: 15/01/2030 to 15/04/2030' }),
    ).toBeVisible();
    expect(sent[0]).toMatchObject({
      start: '2015-01-02',
      months: 120,
      capital: 1_000_000,
      cost_share_pct: 50,
      rule: { kind: 'fixed', amount: 4_000, indexed: true },
      returns: { mode: 'mix' },
      market: { assets: [{ symbol: 'SPY' }] },
    });
    expect(card('The money ends')).toHaveTextContent('15/04/2030');
    expect(card('The money ends')).toHaveAttribute(
      'title',
      expect.stringContaining('From month 3 no month is paid in full again'),
    );
    expect(card('Return needed')).toHaveTextContent('4.12%');
    expect(card('Return needed')).toHaveTextContent('A constant one a year, for the plan to last');
    expect(card('Left at the end')).toHaveTextContent('₪0.00');
    expect(card('Taken, net')).toHaveTextContent('₪27,000.00');
    expect(card('Tax paid')).toHaveTextContent('₪1,500.00');
    expect(card('Fees and commissions')).toHaveTextContent('₪150.00');
    expect(screen.getByText('After the last published CPI it is held flat')).toBeVisible();
    // The two bounds of the tax beside the plan: for a fixed amount, how long it lasts.
    const bounds = screen.getByRole('table', { name: 'Tax bounds' });
    const rows = within(bounds)
      .getAllByRole('row')
      .map((r) =>
        within(r)
          .queryAllByRole('cell')
          .map((cell) => cell.textContent),
      );
    expect(rows.slice(1)).toEqual([
      ['0%: everything sold is gain', 'Until 15/04/2030', '₪0.00', '₪1,500.00'],
      ['50.00%: as entered', 'Until 15/04/2030', '₪0.00', '₪1,500.00'],
      ['100%: only growth is gain', 'All of it', '₪1,500.00', '₪1,500.00'],
    ]);
    // A row a year, and the months as a file.
    const years = screen.getByRole('table', { name: 'Withdrawals by year' });
    expect(within(years).getAllByRole('row')).toHaveLength(2);
    expect(screen.getByRole('button', { name: 'Download CSV: withdrawals' })).toBeVisible();
    expect(screen.getByRole('img', { name: /^Balance and monthly income/ })).toBeVisible();
  });

  it('runs a percent on an assumed return and leads with the income', async () => {
    const user = userEvent.setup();
    const lasting = {
      ...WITHDRAW_RESULT,
      summary: { ...WITHDRAW_RESULT.ceiling, cost_share: 0.5 },
    };
    const sent = stub(lasting);
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'The account grows by' }), [
      'assumed',
    ]);
    expect(screen.getByText(/its mix is not used/)).toBeVisible();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Withdrawal rule' }), [
      'percent',
    ]);
    // The fields of the other rule and of the other source are not offered.
    expect(screen.queryByRole('spinbutton', { name: 'Amount ₪ a month, net' })).toBeNull();
    const percent = screen.getByRole('spinbutton', { name: 'Sold % a year' });
    await user.clear(percent);
    await user.type(percent, '6');
    await user.tab();
    await user.click(screen.getByRole('button', { name: 'Run' }));

    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(sent[0]).toMatchObject({
      rule: { kind: 'percent', percent: 6 },
      returns: { mode: 'assumed', yearly_pct: 5 },
    });
    expect(card('Income, first month')).toHaveTextContent('₪10,000.00');
    expect(card('Lowest month, real')).toHaveTextContent('₪9,800.00');
    expect(screen.queryByText('The money ends', { selector: 'dt' })).toBeNull();
    const bounds = screen.getByRole('table', { name: 'Tax bounds' });
    expect(
      within(bounds)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toEqual(['Cost share', 'Taken, net', 'Lowest month, real', 'Tax paid']);
    expect(usePlannerStore.getState().withdraw).toMatchObject({ rule: 'percent', percent: 6 });
  });

  it('runs a target balance and shows what was put in from outside', async () => {
    const user = userEvent.setup();
    const injecting = {
      ...WITHDRAW_RESULT,
      summary: {
        ...WITHDRAW_RESULT.summary,
        injected: 3_000,
        injected_real: 2_950,
        injected_pv: 2_900,
        largest_injection: 2_000,
        months_injecting: 2,
        flow_real: 23_450,
      },
      rows: WITHDRAW_RESULT.rows.map((r) => ({ ...r, injected: r.month < 2 ? 0 : 1_500 })),
    };
    const sent = stub(injecting);
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Withdrawal rule' }), ['target']);
    expect(screen.queryByRole('spinbutton', { name: 'Amount ₪ a month, net' })).toBeNull();
    const fill = async (name: string, value: string) => {
      const field = screen.getByRole('spinbutton', { name });
      await user.clear(field);
      await user.type(field, value);
      await user.tab();
    };
    await fill('Target balance ₪', '900000');
    await fill('Least ₪ a month', '-2000');
    await fill('Injection cap ₪ a month', '1500');
    await user.click(screen.getByRole('button', { name: 'Run' }));

    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(sent[0]).toMatchObject({
      rule: { kind: 'target', target: 900_000, least: -2_000, most: null, cap: 1_500 },
    });
    expect(card('The plan fails')).toHaveTextContent('15/04/2030');
    expect(card('Injected')).toHaveTextContent('₪3,000.00');
    expect(card('Injected')).toHaveAttribute('title', expect.stringContaining('₪2,900.00'));
    expect(card('Net cash flow, real')).toHaveTextContent('₪23,450.00');
    expect(screen.getByText(/^Injected a month/)).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'Injected' })).toBeInTheDocument();
  });

  it('runs guardrails with a pension and a dated need, and shows the needs paid', async () => {
    const user = userEvent.setup();
    const sent = stub({
      ...WITHDRAW_RESULT,
      summary: { ...WITHDRAW_RESULT.summary, spent: 50_000, spent_real: 49_000 },
      rows: WITHDRAW_RESULT.rows.map((r) => ({ ...r, spent: r.month === 2 ? 50_000 : 0 })),
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Withdrawal rule' }), [
      'guardrails',
    ]);
    const fill = async (name: string, value: string) => {
      const field = screen.getByRole('spinbutton', { name });
      await user.clear(field);
      await user.type(field, value);
      await user.tab();
    };
    await fill('Initial rate % a year', '4.5');
    await fill('Pension ₪ a month, net', '3000');
    await user.click(screen.getByRole('button', { name: 'Add a need or money in' }));
    await fill('Amount 1', '50000');
    await user.click(screen.getByRole('button', { name: 'Run' }));

    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(sent[0]).toMatchObject({
      rule: { kind: 'guardrails', rate: 4.5, rail: 20, step: 10, skip: true, protect: 15 },
      needs: {
        birth: '1980-01-01',
        pension: 3_000,
        pension_age: 67,
        events: [{ kind: 'spend', amount: 50_000, on: '2016-01-02', every_years: 0 }],
      },
    });
    expect(card('Needs paid')).toHaveTextContent('₪50,000.00');
    expect(screen.getByRole('columnheader', { name: 'Needs paid' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Remove need 1' }));
    expect(screen.queryByRole('spinbutton', { name: 'Amount 1' })).toBeNull();
  });

  it('shows when a percent was emptied by the fees, and counts one year as one', async () => {
    const user = userEvent.setup();
    stub({ ...WITHDRAW_RESULT, months: 12 });
    usePlannerStore.getState().setWithdraw({ rule: 'percent' });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    // The fixture's plan ran out in month 3: under a percent that is said first.
    expect(card('The money ends')).toHaveTextContent('15/04/2030');
    expect(card('The money ends')).toHaveAttribute('title', expect.stringContaining('2 months'));
    expect(card('Income, first month')).toBeVisible();
    // The note no longer promises that the account never ends.
    expect(screen.getByText(/a fee larger than what is left can/)).toBeVisible();
  });

  it('counts a short month that the money came back after, and does not call it the end', async () => {
    const user = userEvent.setup();
    const back = {
      ...WITHDRAW_RESULT,
      summary: {
        ...WITHDRAW_RESULT.ceiling,
        months_paid: 2,
        short_months: 1,
        first_short_month: 2,
        first_short_on: '2030-03-15',
      },
    };
    stub(back);
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(card('Lasts')).toHaveTextContent('All 3 months');
    expect(card('Lasts')).toHaveAttribute(
      'title',
      '1 month not paid in full, the first on 15/03/2030; the others were',
    );
  });

  it('says whose mix it runs when the two options have forms of their own', () => {
    stub();
    usePlannerStore.setState({ same: readSame(false) });
    usePlannerStore.getState().swap('b');
    usePlannerStore.getState().update({
      assets: [{ symbol: 'QQQ', weight: 1, currency: 'USD', dividendYield: 0 }],
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    expect(screen.getByText(/^Runs option B’s mix \(the one on screen\): QQQ 100%/)).toBeVisible();
  });

  it('includes an apartment the owner keeps, and shows it in what is left', async () => {
    const user = userEvent.setup();
    const sent = stub(WITHDRAW_HOME_RESULT);
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    // Its fields only when it is included.
    expect(screen.queryByRole('spinbutton', { name: 'Value today ₪' })).toBeNull();
    await user.click(fold('The apartment'));
    await user.click(screen.getByRole('checkbox', { name: 'Include an apartment I own' }));
    expect(screen.getByRole('spinbutton', { name: 'Value today ₪' })).toBeVisible();
    // Rent only when it is rented out; the year of a sale only when it is sold on a date.
    expect(screen.queryByRole('spinbutton', { name: 'Rent ₪ a month' })).toBeNull();
    await user.selectOptions(screen.getByRole('combobox', { name: 'The apartment is' }), [
      'rent_out',
    ]);
    expect(screen.getByRole('spinbutton', { name: 'Rent ₪ a month' })).toBeVisible();
    expect(screen.queryByRole('spinbutton', { name: 'Sold after, years' })).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(sent[0]).toMatchObject({
      home: { value: 2_000_000, use: 'rent_out', rent: 5_500, role: 'kept' },
    });
    expect(card('The apartment')).toHaveTextContent('Kept');
    expect(card('The apartment')).toHaveAttribute(
      'title',
      expect.stringContaining('₪1,900,000.00'),
    );
    expect(card('Net worth at the end')).toHaveTextContent('₪1,900,000.00');
    // At the floor of the tax the account emptied sooner, and the apartment was sold then.
    const bounds = screen.getByRole('table', { name: 'Tax bounds' });
    expect(
      within(bounds)
        .getAllByRole('columnheader')
        .map((h) => h.textContent),
    ).toContain('The apartment');
    expect(within(bounds).getByText('Forced sale on 15/03/2030')).toBeVisible();
    const years = screen.getByRole('table', { name: 'Withdrawals by year' });
    expect(within(years).getByRole('columnheader', { name: 'Apartment, cash' })).toBeVisible();
    expect(within(years).getByText('₪6,000.00')).toBeVisible();
  });

  it('sells the apartment on a date and says when', async () => {
    const user = userEvent.setup();
    const sent = stub(WITHDRAW_SOLD_RESULT);
    usePlannerStore.getState().setWithdraw({
      home: { ...usePlannerStore.getState().withdraw.home, include: true },
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Its sale' }), ['on_date']);
    const after = screen.getByRole('spinbutton', { name: 'Sold after, years' });
    await user.clear(after);
    await user.type(after, '3');
    await user.tab();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(sent[0]).toMatchObject({ home: { role: 'on_date', sell_after_months: 36 } });
    expect(card('The apartment')).toHaveTextContent('Sold on 15/03/2030');
    expect(card('The apartment')).toHaveAttribute(
      'title',
      expect.stringContaining('On the date set'),
    );
    expect(usePlannerStore.getState().withdraw.home).toMatchObject({
      role: 'on_date',
      sellAfter: 3,
    });
  });

  it('runs the plan on every start of history: what is left as a histogram', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/withdraw': () => jsonResponse(WITHDRAW_RESULT),
      '/api/planner/withdraw/study': (_url, init) => {
        sent.push(body(init));
        return jsonResponse(WITHDRAW_MANY_RESULT);
      },
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run history' }));

    expect(
      await screen.findByRole('heading', { name: 'History: 3 starts, 15/01/2002 to 15/03/2002' }),
    ).toBeVisible();
    expect(sent[0]).toMatchObject({ months: 120, sustain_pct: 95 });
    // The plan itself is run with it.
    expect(screen.getByRole('heading', { name: /^Withdrawals:/ })).toBeVisible();
    expect(card('Lasts in')).toHaveTextContent('Lasts in66.67%of the 3 starts'); // the count under it
    expect(card('Lasts in')).toHaveAttribute('title', expect.stringContaining('33.33% to 100.00%'));
    expect(card('Sustainable amount')).toHaveTextContent('₪5,250.00');
    expect(card('Horizon')).toHaveTextContent('6.58 years');
    expect(screen.queryByText('Capital needed', { selector: 'dt' })).toBeNull();
    expect(card('Independent terms, about')).toHaveTextContent('1.0');
    // What is left: as a percent of the start, in shekels of the first day, the ran-out apart.
    const chart = screen.getByRole('img', { name: /^What is left, as a percent of the start/ });
    expect(chart).toBeVisible();
    expect(within(chart).getByText('Ran out: 1 of 3 (33.33%)')).toBeVisible();
    expect(screen.getByText(/^Of the 2 that lasted, the median is 84.00%/)).toBeVisible();
    await user.click(screen.getByRole('checkbox', { name: 'As a percent of the start' }));
    expect(screen.getByRole('img', { name: /^What is left, in shekels/ })).toBeVisible();
    expect(screen.getByText(/^Of the 2 that lasted, the median is ₪840,000.00/)).toBeVisible();
    // The share still paying over the years, and the bounds as numbers.
    expect(
      screen.getByRole('img', { name: /^The share of the starts still paying/ }),
    ).toBeVisible();
    const bounds = screen.getByRole('table', { name: 'Tax bounds over the starts' });
    expect(within(bounds).getAllByRole('row')).toHaveLength(4);
    expect(within(bounds).getByText('33.33%')).toBeVisible();
    expect(screen.getByText(/^Earlier starts cannot run: AAPL has no data before/)).toBeVisible();
    // An assumption: in the fold, open or not by whether the tab was seen (UT7).
    expect(
      screen
        .getByText('The CPI is assumed: every window has the same inflation')
        .closest('details'),
    ).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Download CSV: withdrawal starts' })).toBeVisible();
  });

  it('simulates worlds, and under a percent rule shows the income as a fan', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    const worlds = {
      ...WITHDRAW_MANY_RESULT,
      method: 'monte_carlo' as const,
      sustainable: null,
      before: null,
      evidence: { independent: null, history_months: null },
      market: { mean_pct: 6.4, sd_pct: 17.2, estimated: true },
      realizations: WITHDRAW_MANY_RESULT.realizations.map((r) => ({
        ...r,
        start: null,
        depleted_month: null,
      })),
    };
    stubApi({
      '/api/planner/withdraw': () => jsonResponse(WITHDRAW_RESULT),
      '/api/planner/withdraw/simulate': (_url, init) => {
        sent.push(body(init));
        return jsonResponse(worlds);
      },
    });
    usePlannerStore.getState().setWithdraw({ rule: 'percent' });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(fold('History and simulated worlds'));
    await user.selectOptions(screen.getByRole('combobox', { name: 'The worlds’ market' }), [
      'monte_carlo',
    ]);
    // A block length belongs to the bootstrap alone.
    expect(screen.queryByRole('spinbutton', { name: 'Block, months' })).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Simulate' }));

    expect(
      await screen.findByRole('heading', { name: 'Simulation: 3 worlds, a modelled market' }),
    ).toBeVisible();
    expect(sent[0]).toMatchObject({ method: 'monte_carlo', runs: 1000, market_mean_pct: null });
    expect(
      screen.getByText(/grows 6.40% a year with a volatility of 17.20%, both estimated/),
    ).toBeVisible();
    expect(screen.getByRole('img', { name: /^The monthly income by year/ })).toBeVisible();
    expect(screen.queryByText('Sustainable amount', { selector: 'dt' })).toBeNull();
    expect(screen.queryByText(/^Ran out/)).toBeNull();
    expect(usePlannerStore.getState().withdraw.many.method).toBe('monte_carlo');
  });

  it('shows a study whose own plan cannot run, and a histogram with none that lasted', async () => {
    const user = userEvent.setup();
    const none = {
      ...WITHDRAW_MANY_RESULT,
      method: 'bootstrap' as const,
      realizations: WITHDRAW_MANY_RESULT.realizations.map((r) => ({ ...r, depleted_month: 9 })),
    };
    stubApi({
      '/api/planner/withdraw': () =>
        jsonResponse({ detail: 'AAPL has no data after 2026-11-20', status: 422 }, 422),
      '/api/planner/withdraw/simulate': () => jsonResponse(none),
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Simulate' }));
    expect(await screen.findByRole('heading', { name: /^Simulation: 3 worlds/ })).toBeVisible();
    expect(
      screen.getByText(/^The plan from the start entered cannot run on its own: AAPL has no data/),
    ).toBeVisible();
    expect(screen.queryByRole('alert')).toBeNull();
    // Nothing lasted: the bar apart, and an axis without a NaN on it.
    const chart = screen.getByRole('img', { name: /^What is left/ });
    expect(within(chart).getByText('Ran out: 3 of 3 (100.00%)')).toBeVisible();
    expect(chart.textContent).not.toContain('NaN');
    expect(screen.getByText('None of the 3 worlds lasted.')).toBeVisible();
  });

  it('links the capital’s cost from the day it was bought, and says when that changes nothing', async () => {
    const user = userEvent.setup();
    const sent = stub();
    const { form, update } = usePlannerStore.getState();
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    expect(screen.getByText(/changes nothing on the nominal tax base/)).toBeVisible();
    act(() => {
      update({ taxes: { ...form.taxes, base: 'law' } });
    });
    expect(screen.getByText(/that cost is linked to its index/)).toBeVisible();
    await user.type(screen.getByLabelText('Capital bought on'), '15/01/2005');
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(sent[0]).toMatchObject({ bought: '2005-01-15', market: { taxes: { base: 'law' } } });
  });

  it('withdraws from what the Market tab’s plan accumulated, lot by lot', async () => {
    const user = userEvent.setup();
    const sent = stub(WITHDRAW_LOTS_RESULT);
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'The account is' }), ['plan']);
    // The capital, its cost share and the first day follow from the plan: they are not typed.
    expect(screen.queryByRole('spinbutton', { name: 'Starting capital ₪' })).toBeNull();
    expect(screen.queryByRole('spinbutton', { name: 'Cost share %' })).toBeNull();
    expect(screen.queryByLabelText('Starts on')).toBeNull();
    expect(screen.queryByRole('combobox', { name: 'The account grows by' })).toBeNull();
    expect(
      screen.getByText(
        /^The withdrawals start on 02\/01\/2025, the day the Market tab’s plan ends/,
      ),
    ).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    expect(sent[0]).toMatchObject({
      start: '2025-01-02',
      returns: { mode: 'mix' },
      plan: { end: '2025-01-02', assets: [{ symbol: 'SPY' }] },
    });
    expect(card('The account')).toHaveTextContent('₪310,000.00');
    expect(card('The account')).toHaveAttribute(
      'title',
      expect.stringContaining('120 deposits from 02/01/2015'),
    );
    // The tax is known lot by lot: no bounds to show.
    expect(screen.queryByRole('table', { name: 'Tax bounds' })).toBeNull();
    expect(screen.getByText(/oldest sold first/)).toBeVisible();
  });

  it('runs both phases below Settings’ threshold in the request, with no progress or Cancel', async () => {
    const user = userEvent.setup();
    useSettingsStore.setState({
      planner: { ...useSettingsStore.getState().planner, background_from_worlds: 5000 },
    });
    let answer: (response: Response) => void = () => undefined;
    stubApi({
      '/api/planner/withdraw': () => jsonResponse(WITHDRAW_LOTS_RESULT),
      '/api/planner/withdraw/retire/simulate': () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'The account is' }), ['plan']);
    await user.click(
      screen.getByRole('checkbox', { name: 'Run the deposit years in every realization' }),
    );
    await user.click(screen.getByRole('button', { name: 'Simulate' }));
    expect(await screen.findByRole('button', { name: 'Simulating…' })).toBeDisabled();
    // Nothing runs in the background, so nothing to watch or cancel.
    expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull();
    answer(
      new Response(JSON.stringify(WITHDRAW_RETIRE_RESULT), {
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    expect(
      await screen.findByRole('heading', { name: /^Simulation: 3 worlds, cut from history/ }),
    ).toBeVisible();
  });

  it('runs both phases on every world, each vehicle alone, and says what is drawn', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/planner/withdraw': () => jsonResponse(WITHDRAW_LOTS_RESULT),
      ...jobRoutes(
        '/api/planner/withdraw/retire/simulate/job',
        '/api/planner/withdraw/jobs',
        WITHDRAW_RETIRE_RESULT,
        (init) => sent.push(body(init)),
      ),
    });
    const store = usePlannerStore.getState();
    store.setWithdraw({ home: { ...store.withdraw.home, include: true } });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    // Only from the Market tab's plan.
    expect(screen.queryByRole('checkbox', { name: /deposit years in every/ })).toBeNull();
    await user.selectOptions(screen.getByRole('combobox', { name: 'The account is' }), ['plan']);
    expect(fold('The apartment')).toBeVisible();
    await user.click(
      screen.getByRole('checkbox', { name: 'Run the deposit years in every realization' }),
    );
    // Born 1980-01-01, the switch on 2025-01-02 at 45: ten years end at 55.
    const age = screen.getByRole('spinbutton', { name: 'Until age' });
    expect(age).toHaveValue(55);
    await user.clear(age);
    await user.type(age, '65');
    await user.tab();
    expect(usePlannerStore.getState().withdraw.years).toBe(20);
    // Two phases hold no apartment: its section is hidden, and it is not sent.
    expect(fold('The apartment')).not.toBeVisible();
    await user.click(fold('History and simulated worlds'));
    expect(screen.getByRole('spinbutton', { name: 'Worlds' })).toHaveValue(500);
    await user.click(
      screen.getByRole('checkbox', { name: 'Shift each world’s mean by its uncertainty' }),
    );
    await user.click(screen.getByRole('button', { name: 'Simulate' }));

    expect(
      await screen.findByRole('heading', {
        name: 'Simulation: 3 worlds, cut from history, both phases',
      }),
    ).toBeVisible();
    expect(sent[0]).toMatchObject({
      start: '2025-01-02',
      months: 240,
      runs: 500,
      capital: 0,
      cost_share_pct: 100,
      retire: { birth: '1980-01-01', early_pct: 47, provident: 'lump_sum', retirement_age: 67 },
      uncertain_mean: true,
      vehicles_sustainable: false,
      plan: { end: '2025-01-02', vehicles: null },
      home: null,
    });
    // Each from its own lots: no bounds, and the shekels of the switch day.
    expect(screen.queryByRole('table', { name: /^Tax bounds/ })).toBeNull();
    expect(card('Lasts in')).toHaveTextContent('Lasts in66.67%of the 3 worlds'); // the count under it
    expect(card('Median taken, real')).toHaveAttribute(
      'title',
      'Net, in shekels of the switch day',
    );
    expect(
      screen.getByText(/^From 11\/2026 on, the market is drawn from 01\/2002–10\/2026/),
    ).toBeVisible();
    expect(
      screen.getByText('This run took 12 s: 3 worlds x 3 alternatives x both phases'),
    ).toBeVisible();
    // The drawn months begin inside the withdrawal years: marked, and the line lighter after.
    const chart = screen.getByRole('img', { name: /^The share of the worlds still paying/ });
    expect(within(chart).getByText('Drawn from here: assumptions only')).toBeVisible();
    expect(
      screen.getByText('Lighter: the share of the worlds drawn there, not history'),
    ).toBeVisible();
    const table = screen.getByRole('table', { name: 'Each vehicle over the worlds' });
    expect(
      within(table)
        .getAllByRole('row')
        .slice(1)
        .map((r) => within(r).getAllByRole('cell')[0]?.textContent),
    ).toEqual(['The plain account', 'A study fund', 'An investment provident fund']);
    await user.click(
      screen.getByRole('button', { name: 'Find each vehicle’s sustainable amount' }),
    );
    await screen.findByRole('heading', { name: /both phases$/ });
    expect(sent[1]).toMatchObject({ vehicles_sustainable: true });
    // An edit since the run: the button would run other inputs, so it goes.
    await user.clear(screen.getByRole('spinbutton', { name: 'Worlds' }));
    await user.type(screen.getByRole('spinbutton', { name: 'Worlds' }), '400');
    await user.tab();
    expect(
      screen.queryByRole('button', { name: 'Find each vehicle’s sustainable amount' }),
    ).toBeNull();
  });

  it('runs the two options side by side when each has settings of its own', async () => {
    const user = userEvent.setup();
    const sent = stub();
    const store = usePlannerStore.getState();
    store.copyFromA('b');
    store.setSame('b', false);
    store.swap('b');
    store.setWithdraw({ rule: 'percent', percent: 5 });
    store.swap('a');
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    expect(screen.getByRole('radio', { name: 'Option A' })).toBeChecked();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    const table = await screen.findByRole('table', { name: 'Side by side' });
    expect(sent).toHaveLength(2);
    const rules = (sent as { rule: { kind: string } }[]).map((request) => request.rule.kind);
    expect(rules.sort()).toEqual(['fixed', 'percent']);
    const rows = within(table)
      .getAllByRole('row')
      .map((r) => within(r).queryAllByRole('cell')[0]?.textContent);
    expect(rows.slice(1)).toEqual(['A: ₪4,000.00 a month, net', 'B: 5% of the account a year']);
    // The full results are of the option on screen.
    expect(screen.getByRole('heading', { name: /^Option A: withdrawals/ })).toBeVisible();
  });

  it('raises the error when neither of the two options can run', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/withdraw': () =>
        jsonResponse({ detail: 'SPY has no data after 2026-11-20', status: 422 }, 422),
    });
    usePlannerStore.getState().copyFromA('b');
    usePlannerStore.getState().setSame('b', false);
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('SPY has no data after');
    expect(screen.queryByRole('table', { name: 'Side by side' })).toBeNull();
  });

  it('shows the same months in reverse order beside the plan', async () => {
    const user = userEvent.setup();
    const back = { ...WITHDRAW_RESULT.ceiling, cost_share: 0.5, balance: 9_000 };
    stub({ ...WITHDRAW_RESULT, reversed: back });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    const table = await screen.findByRole('table', { name: 'The months in reverse order' });
    const rows = within(table)
      .getAllByRole('row')
      .map((r) =>
        within(r)
          .queryAllByRole('cell')
          .map((cell) => cell.textContent),
      );
    expect(rows.slice(1)).toEqual([
      ['As it happened', 'Until 15/04/2030', '₪0.00', '₪27,000.00'],
      ['In reverse', 'All of it', '₪9,000.00', '₪27,000.00'],
    ]);
  });

  it('links each section to the learn page that explains it', async () => {
    const user = userEvent.setup();
    stub();
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    const links = screen.getAllByRole('link').map((link) => link.getAttribute('href'));
    expect(links).toEqual(
      expect.arrayContaining(['#cost-basis', '#withdrawals', '#sustainable-withdrawals']),
    );
    await user.click(screen.getByRole('link', { name: 'How much can be taken' }));
    expect(useUiStore.getState().learnFor).toBe(`${PAGE_PREFIX}sustainable-withdrawals`);
  });

  it('folds the apartment and the studies, and says in their summary what will run', async () => {
    const user = userEvent.setup();
    stub();
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    const apartment = fold('The apartment').closest('details');
    const studies = fold('History and simulated worlds').closest('details');
    expect([apartment?.open, studies?.open]).toEqual([false, false]);
    expect(apartment).toHaveTextContent('Not included');
    expect(studies).toHaveTextContent('1,000 worlds, cut from history; lasts in 95%');
    await user.click(fold('The apartment'));
    await user.click(screen.getByRole('checkbox', { name: 'Include an apartment I own' }));
    await user.click(fold('The apartment'));
    expect(apartment?.open).toBe(false);
    expect(apartment).toHaveTextContent('₪2,000,000.00, lived in, kept');
    // An apartment that was included opens with the tab.
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    const again = screen.getAllByText('The apartment', { selector: 'summary > :first-child' });
    expect(again.at(-1)?.closest('details')?.open).toBe(true);
  });

  it('puts the study a button ran before the plan, and the plan’s tables before its chart', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/withdraw': () => jsonResponse(WITHDRAW_RESULT),
      '/api/planner/withdraw/study': () => jsonResponse(WITHDRAW_MANY_RESULT),
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run history' }));
    const history = await screen.findByRole('heading', { name: /^History:/ });
    const plan = screen.getByRole('heading', { name: /^Withdrawals:/ });
    const before = (a: Element, b: Element) =>
      Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    expect(before(history, plan)).toBe(true);
    // The plan: its answer, then its chart (UT7), then its tables, and the file last.
    const bounds = screen.getByRole('table', { name: 'Tax bounds' });
    const years = screen.getByRole('table', { name: 'Withdrawals by year' });
    const chart = screen.getByRole('img', { name: /^Balance and monthly income/ });
    const file = screen.getByRole('button', { name: 'Download CSV: withdrawals' });
    expect([before(chart, bounds), before(bounds, years), before(years, file)]).toEqual([
      true,
      true,
      true,
    ]);
    // The study's file comes after its charts too.
    const histogram = screen.getByRole('img', { name: /^What is left/ });
    const starts = screen.getByRole('button', { name: 'Download CSV: withdrawal starts' });
    expect(before(histogram, starts)).toBe(true);
  });

  it('keeps the results and the focus when the other option is put on screen', async () => {
    const user = userEvent.setup();
    stub();
    const store = usePlannerStore.getState();
    store.copyFromA('b');
    store.setSame('b', false);
    renderWithQuery(<PlannerPage className={undefined} />);
    await user.click(screen.getByRole('tab', { name: 'Withdraw' }));
    const panel = screen.getByRole('tabpanel', { name: 'Withdraw' });
    await user.click(within(panel).getByRole('button', { name: 'Run' }));
    await within(panel).findByRole('table', { name: 'Side by side' });
    await user.click(within(panel).getByRole('radio', { name: 'Option B' }));
    expect(within(panel).getByRole('radio', { name: 'Option B' })).toHaveFocus();
    expect(within(panel).getByRole('table', { name: 'Side by side' })).toBeVisible();
  });

  it('says which option its results were run for once the two options are apart', async () => {
    const user = userEvent.setup();
    stub();
    renderWithQuery(<PlannerPage className={undefined} />);
    await user.click(screen.getByRole('tab', { name: 'Withdraw' }));
    const panel = screen.getByRole('tabpanel', { name: 'Withdraw' });
    await user.click(within(panel).getByRole('button', { name: 'Run' }));
    await within(panel).findByRole('heading', { name: /^Withdrawals:/ });
    await user.click(
      within(panel).getByRole('checkbox', { name: 'Option B is the same as option A' }),
    );
    await user.click(within(panel).getByRole('radio', { name: 'Option B' }));
    expect(within(panel).getByRole('heading', { name: /^Option A: withdrawals/ })).toBeVisible();
  });

  it('opens the apartment’s section when the option put on screen has one', async () => {
    const user = userEvent.setup();
    stub();
    const store = usePlannerStore.getState();
    store.copyFromA('b');
    store.setSame('b', false);
    store.swap('b');
    store.setWithdraw({ home: { ...store.withdraw.home, include: true } });
    store.swap('a');
    renderWithQuery(<PlannerPage className={undefined} />);
    await user.click(screen.getByRole('tab', { name: 'Withdraw' }));
    const panel = screen.getByRole('tabpanel', { name: 'Withdraw' });
    expect(fold('The apartment').closest('details')?.open).toBe(false);
    await user.click(within(panel).getByRole('radio', { name: 'Option B' }));
    expect(fold('The apartment').closest('details')?.open).toBe(true);
  });

  it('shows why a plan cannot run and drops the earlier results', async () => {
    const user = userEvent.setup();
    let fail = false;
    stubApi({
      '/api/planner/withdraw': () =>
        fail
          ? jsonResponse({ detail: 'SPY has no data before 2021-02-22', status: 422 }, 422)
          : jsonResponse(WITHDRAW_RESULT),
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('heading', { name: /^Withdrawals:/ });
    fail = true;
    await user.click(screen.getByRole('button', { name: 'Run' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('SPY has no data before');
    expect(screen.queryByRole('heading', { name: /^Withdrawals:/ })).toBeNull();
  });
});

describe('PlannerWithdraw errors (ADR 0081)', () => {
  it('shows a start before the data under Starts on, and the years under Years', async () => {
    const user = userEvent.setup();
    let field = 'withdraw_start';
    stubApi({
      '/api/planner/withdraw': () =>
        jsonResponse(
          {
            status: 422,
            title: 'Unprocessable Content',
            detail: 'AAPL has no data before 2001-12-24: start the plan later',
            code: 'invalid_plan',
            field,
            ...(field === 'withdraw_start' ? { fix: '2001-12-24' } : {}),
          },
          422,
        ),
    });
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    expect(screen.getByRole('region', { name: 'What this tab answers' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Run' }));
    await user.click(await screen.findByRole('button', { name: 'Start on 24/12/2001' }));
    expect(usePlannerStore.getState().withdraw.start).toBe('2001-12-24');

    field = 'withdraw_years';
    await user.click(screen.getByRole('button', { name: 'Run' }));
    const years = screen.getByRole('spinbutton', { name: 'Years' });
    await vi.waitFor(() => {
      expect(years).toHaveAttribute('aria-invalid', 'true');
    });
    expect(years).toHaveAccessibleDescription(/no data before 24\/12\/2001/);
    expect(screen.queryByRole('button', { name: /^Start on/ })).not.toBeInTheDocument();
    // The run reads the Market tab's inputs too, so an edit there clears the error.
    act(() => {
      usePlannerStore.getState().update({ end: '2024-01-02' });
    });
    expect(years).not.toHaveAttribute('aria-invalid');
  });

  it('runs the plan on every ticked method and reads their spread (model risk, TY11)', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    const row = (method: string, lasts: number, extra = {}) => ({
      method,
      planned: method === 'bootstrap',
      count: 40,
      lasts,
      p10: 100_000,
      p50: 400_000,
      p90: 900_000,
      met: null,
      left_real: 350_000,
      note: null,
      error: null,
      ...extra,
    });
    const risk = {
      warnings: [],
      assumptions: ['Each method draws its worlds with the same seed.'],
      objective: 'end_value',
      rows: [
        row('windows', 0.9),
        row('bootstrap', 0.75),
        row('regimes', 0.6, { note: 'Two regimes from the form' }),
        row('families', 0, {
          lasts: null,
          p10: null,
          p50: null,
          p90: null,
          left_real: null,
          error: 'A modelled market on an assumed return needs its volatility',
        }),
      ],
      spread: { lasts: 0.3, p50: 0, met: null, left_real: 0 },
      depends: true,
      sentence: 'The answer depends on the assumption.',
    };
    stubApi(
      jobRoutes(
        '/api/planner/withdraw/model-risk/job',
        '/api/planner/withdraw/model-risk/jobs',
        risk,
        (init) => sent.push(body(init)),
      ),
    );
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.click(fold('History and simulated worlds'));
    await user.click(screen.getByRole('checkbox', { name: 'stationary blocks' }));
    await user.click(screen.getByRole('button', { name: 'Model risk' }));

    const table = await screen.findByRole('table', {
      name: 'Model risk: the same plan on every method',
    });
    expect(sent[0]).toMatchObject({
      method: 'bootstrap',
      methods: ['windows', 'bootstrap', 'iid', 'monte_carlo', 'families', 'regimes'],
    });
    const rows = within(table)
      .getAllByRole('row')
      .slice(1)
      .map((r) => within(r).getAllByRole('cell')[0]?.textContent);
    expect(rows).toEqual([
      'every start of history',
      'cut from history (the plan’s)',
      'two regimes',
      'K2’s family',
      'Spread: the largest less the smallest',
    ]);
    expect(within(table).getByText('30.00 points')).toBeVisible();
    expect(within(table).getByText('Two regimes from the form')).toBeVisible();
    expect(
      within(table).getByText('A modelled market on an assumed return needs its volatility'),
    ).toBeVisible();
    expect(screen.getByText('The answer depends on the assumption.')).toBeVisible();
    // An edit is another plan: the table goes until it runs again.
    await user.click(screen.getByRole('checkbox', { name: 'stationary blocks' }));
    expect(screen.queryByRole('table', { name: /^Model risk/ })).toBeNull();
    // No method ticked, nothing to run.
    for (const name of [
      'every start of history',
      'cut from history',
      'stationary blocks',
      'single months',
      'a modelled market',
      'K2’s family',
      'two regimes',
    ]) {
      await user.click(screen.getByRole('checkbox', { name }));
    }
    expect(screen.getByRole('button', { name: 'Model risk' })).toBeDisabled();
  });

  it('runs no model risk on both phases, and says so', async () => {
    const user = userEvent.setup();
    stub();
    renderWithQuery(<PlannerWithdraw hidden={false} />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'The account is' }), ['plan']);
    await user.click(
      screen.getByRole('checkbox', { name: 'Run the deposit years in every realization' }),
    );
    expect(screen.queryByRole('button', { name: 'Model risk' })).toBeNull();
    expect(
      screen.getByText('Both phases run no model risk: run the withdrawals alone for that.'),
    ).toBeInTheDocument();
  });
});
