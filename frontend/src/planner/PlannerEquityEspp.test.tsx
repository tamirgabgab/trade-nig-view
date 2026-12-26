import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { EquityPlan } from '../api/planner.ts';
import {
  EQUITY_DEFAULTS,
  ESPP_DEFAULTS,
  RSU_DEFAULTS,
  useEquityStore,
} from '../store/equityStore.ts';
import { renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { PlannerEquity } from './PlannerEquity.tsx';
import { PlannerEquityResults } from './PlannerEquityResults.tsx';

const T = 1_656_633_600; // 2022-07-01
const LOT = {
  kind: 'espp' as const,
  symbol: 'AAPL',
  currency: 'USD',
  bought: T,
  start: T - 181 * 86_400,
  shares: 100,
  price_paid: 85,
  reference: 100,
  capital_from: T + 730 * 86_400,
  sold: true,
  sale: T + 731 * 86_400,
  sale_price: 150,
  rate: 3.5,
  spent: 29_750,
  proceeds: 52_500,
  work: 5_250,
  capital: 17_500,
  income: 2_000,
  surtax: 0,
  insurance: 600,
  capital_tax: 4_375,
  tax: 6_975,
  net: 45_525,
  index_net: 40_000,
};
const RULE = { chosen: false, net: 45_600, tax: 6_975, gain: 15_000, effective_rate: 0.3 };
const PLAN: EquityPlan = {
  index_symbol: 'SPY',
  hold_years: 3,
  last: T + 900 * 86_400,
  lots: [LOT, { ...LOT, bought: T + 184 * 86_400, sold: false, net: 30_000 }],
  years: [
    {
      year: 2022,
      salary: 300_000,
      contributed: 30_000,
      refunded: 75,
      proceeds: 0,
      work: 0,
      capital: 0,
      losses: 0,
      income: 0,
      surtax: 0,
      insurance: 0,
      capital_tax: 0,
      tax: 0,
      cash: -29_925,
    },
  ],
  summary: {
    shares: 200,
    unvested: 0,
    contributed: 60_000,
    refunded: 75,
    spent: 59_500,
    proceeds: 52_500,
    tax: 9_000,
    apart_tax: null,
    unsold_value: 33_000,
    unsold_tax: 3_000,
    net: 75_600,
    gain: 15_600,
    effective_rate: 0.3,
    index_net: 70_000,
    index_gain: 10_000,
  },
  rules: [
    { ...RULE, sale: 'quick' },
    { ...RULE, sale: 'capital', chosen: true, net: 75_600 },
    { ...RULE, sale: 'hold' },
    { ...RULE, sale: 'keep' },
  ],
  curve: {
    time: [T, T + 31 * 86_400],
    contributed: [5_000, 10_000],
    plan: [5_100, 10_400],
    index: [5_050, 10_100],
  },
  skipped: 0,
  warnings: [],
  assumptions: ['Dividends are not modelled: the prices are split-adjusted only'],
  verified: false,
};

beforeEach(() => {
  useEquityStore.setState({ ...EQUITY_DEFAULTS });
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('PlannerEquityEspp', () => {
  it('asks for the ESPP stock and the salary first', async () => {
    stubApi({ '/api/symbols': { body: SYMBOLS } });
    renderWithQuery(<PlannerEquity hidden={false} />);
    expect(screen.getByText('Set the ESPP stock above to see the plan.')).toBeVisible();
    useEquityStore.getState().setStock('espp', 'AAPL');
    const results = screen.getByRole('group', { name: 'ESPP results' });
    expect(
      await within(results).findByText('Type the gross salary to see the plan.'),
    ).toBeVisible();
  });

  it('sends the plan, shows the summary, the rules, the lots and the years', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/planner/equity-plan': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return Promise.resolve(new Response(JSON.stringify(PLAN), { status: 200 }));
      },
    });
    useEquityStore.getState().setStock('espp', 'AAPL');
    useEquityStore.getState().update({ salary: 25_000 });
    renderWithQuery(<PlannerEquity hidden={false} />);
    const rules = await screen.findByRole('table', { name: 'Sale rules compared' });
    const now = new Date().getFullYear();
    expect(sent.at(-1)).toEqual({
      fx_source: 'boi',
      espp: {
        symbol: 'AAPL',
        start: `${String(now - 5)}-01-01`,
        contribution: 15,
        discount: 15,
        lookback_months: 6,
        limit: true,
        leftover: 'carry',
        track: '102',
        period_start: 'purchase',
        sale: 'capital',
        hold_years: 3,
      },
      salary: 25_000,
      growth_pct: 0,
      year: now,
      points: 2.25,
      insurance: true,
      linkage: 'currency',
      index_symbol: 'SPY',
      assumed_cpi_pct: 2,
    });
    expect(within(rules).getByText('At the end of the 24 months (chosen)')).toBeVisible();
    expect(within(rules).getAllByText('30.00%')).toHaveLength(4);
    expect(within(rules).getByText('After 3 years')).toBeVisible();
    expect(screen.getByText('₪75,600.00', { selector: 'dd' })).toBeVisible();
    expect(screen.getByText('Unsold, after tax')).toBeVisible();
    expect(screen.getByText(/Not verified/)).toBeVisible();
    const lots = screen.getByRole('table', { name: 'ESPP lots' });
    expect(within(lots).getByText('01/07/2022')).toBeVisible();
    expect(within(lots).getAllByText('$85.00')).toHaveLength(2);
    expect(within(lots).getByText('Unsold')).toBeVisible();
    expect(
      within(screen.getByRole('table', { name: 'ESPP years' })).getByText('−₪29,925.00'),
    ).toBeVisible();
    expect(screen.getByRole('img', { name: /ESPP and SPY/ })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Download CSV: ESPP lots' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Download CSV: ESPP years' })).toBeVisible();

    const hold = screen.getByRole('spinbutton', { name: 'Years held' });
    expect(hold).toBeDisabled();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Sell each lot' }), 'hold');
    expect(hold).toBeEnabled();
    // A choice against the official rule says so under it (ES7).
    expect(screen.queryByText(/form 926/)).not.toBeInTheDocument();
    await user.selectOptions(screen.getByRole('combobox', { name: '24 months from' }), 'offering');
    expect(screen.getByText(/form 926/)).toBeVisible();
    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Tax track' }),
      'No trustee, section 102(c)',
    );
    expect(screen.getByRole('combobox', { name: '24 months from' })).toBeDisabled();
    expect(screen.queryByText(/form 926/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Section 345A/)).not.toBeInTheDocument();
    await user.click(screen.getByRole('checkbox', { name: /National Insurance/ }));
    expect(screen.getByText(/Section 345A/)).toBeVisible();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Cost linked to' }), 'The CPI');
    await waitFor(() => {
      expect(sent.at(-1)).toMatchObject({
        espp: { sale: 'hold', track: '3i' },
        insurance: false,
        linkage: 'cpi',
      });
    });
    expect(useEquityStore.getState().esppPlan).toEqual({
      ...ESPP_DEFAULTS,
      sale: 'hold',
      track: '3i',
      periodStart: 'offering',
    });
  });

  it('says why the plan could not be computed', async () => {
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/planner/equity-plan': { status: 422, body: { detail: 'No daily bars for AAPL' } },
    });
    useEquityStore.getState().setStock('espp', 'AAPL');
    useEquityStore.getState().update({ salary: 25_000 });
    renderWithQuery(<PlannerEquity hidden={false} />);
    expect(await screen.findByText(/The plan could not be computed/)).toHaveTextContent(
      'No daily bars for AAPL',
    );
  });
});

const RSU_LOT = {
  ...LOT,
  kind: 'rsu' as const,
  start: T - 400 * 86_400,
  price_paid: 0,
  spent: 0,
};
const RSU_PLAN: EquityPlan = {
  ...PLAN,
  lots: [RSU_LOT],
  summary: { ...PLAN.summary, contributed: 0, refunded: 0, unvested: 12.5 },
};

describe('PlannerEquity plan views', () => {
  it('sends the RSU plan alone and shows its vests', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/planner/equity-plan': (_url, init) => {
        sent.push(JSON.parse(init?.body as string));
        return Promise.resolve(new Response(JSON.stringify(RSU_PLAN), { status: 200 }));
      },
    });
    useEquityStore.getState().update({ salary: 25_000 });
    renderWithQuery(<PlannerEquity hidden={false} />);
    await user.click(screen.getByRole('tab', { name: 'RSU' }));
    expect(screen.getByText('Set the RSU stock above to see the plan.')).toBeVisible();
    useEquityStore.getState().setStock('rsu', 'MSFT');
    const lots = await screen.findByRole('table', { name: 'RSU lots' });
    const now = new Date().getFullYear();
    expect(sent.at(-1)).toEqual({
      fx_source: 'boi',
      rsu: {
        symbol: 'MSFT',
        start: `${String(now - 5)}-01-01`,
        grant: 10_000,
        grant_in: 'value',
        grants: 5,
        vest_years: 4,
        cliff_months: 12,
        vest_every: 3,
        sale: 'capital',
        hold_years: 3,
      },
      salary: 25_000,
      growth_pct: 0,
      year: now,
      points: 2.25,
      insurance: true,
      linkage: 'currency',
      index_symbol: 'SPY',
      assumed_cpi_pct: 2,
    });
    const headers = within(lots)
      .getAllByRole('columnheader')
      .map((th) => th.textContent);
    expect(headers).toContain('Vested');
    expect(headers).toContain('Sale rate ₪/$');
    expect(within(lots).getAllByText('3.500')[0]).toBeVisible();
    expect(headers).not.toContain('Price paid');
    expect(screen.getByText('Unvested shares')).toBeVisible();
    expect(screen.queryByText('Contributed')).toBeNull();
    expect(screen.getByRole('img', { name: /RSU and SPY/ })).toBeVisible();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Vests' }), '1');
    await waitFor(() => {
      expect(sent.at(-1)).toMatchObject({ rsu: { vest_every: 1 } });
    });
    expect(useEquityStore.getState().rsuPlan).toEqual({ ...RSU_DEFAULTS, vestEvery: 1 });
  });

  it('sends both plans together and shows their tax apart', async () => {
    const user = userEvent.setup();
    const sent: { espp?: unknown; rsu?: unknown }[] = [];
    const together: EquityPlan = {
      ...PLAN,
      lots: [LOT, RSU_LOT],
      summary: { ...PLAN.summary, apart_tax: 8_000 },
    };
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/planner/equity-plan': (_url, init) => {
        sent.push(JSON.parse(init?.body as string) as { espp?: unknown; rsu?: unknown });
        return Promise.resolve(new Response(JSON.stringify(together), { status: 200 }));
      },
    });
    useEquityStore.getState().setStock('espp', 'AAPL');
    useEquityStore.getState().update({ salary: 25_000 });
    renderWithQuery(<PlannerEquity hidden={false} />);
    await user.click(screen.getByRole('tab', { name: 'Together' }));
    expect(screen.getByText('Set the RSU stock above to see the plan.')).toBeVisible();
    useEquityStore.getState().setStock('rsu', 'AAPL');
    const lots = await screen.findByRole('table', { name: 'Together lots' });
    expect(sent.at(-1)?.espp).toBeDefined();
    expect(sent.at(-1)?.rsu).toBeDefined();
    expect(within(lots).getByText('RSU')).toBeVisible();
    expect(within(lots).getByText('ESPP')).toBeVisible();
    expect(screen.getByText('Tax, each plan alone')).toBeVisible();
    expect(screen.getByText('₪8,000.00', { selector: 'dd' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Download CSV: Together lots' })).toBeVisible();
  });
});

test('with Hide amounts on, a lot’s whole shares are hidden and its closes stay (QW5)', () => {
  setAmountsHidden(true);
  renderWithQuery(<PlannerEquityResults plan={PLAN} name="ESPP" />);
  setAmountsHidden(false);
  const lots = screen.getByRole('table', { name: 'ESPP lots' });
  expect(within(lots).queryByText('100')).toBeNull();
  expect(within(lots).getAllByText('$85.00')).toHaveLength(2);
});
