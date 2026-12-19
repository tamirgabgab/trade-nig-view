import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { EquityWorlds } from '../api/planner.ts';
import { EQUITY_DEFAULTS, readEquity, useEquityStore } from '../store/equityStore.ts';
import { jobRoutes, renderWithQuery, stubApi } from '../test/render.tsx';
import { EQUITY_SETTINGS_DEFAULTS } from '../store/equitySettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { worldsRequest } from './equityPlan.ts';
import { PlannerEquityWorlds } from './PlannerEquityWorlds.tsx';
import { PlannerEquityWorldsResults } from './PlannerEquityWorldsResults.tsx';

const bands = (base: number) => ({
  p10: [base * 0.8, base * 1.6],
  p25: [base * 0.9, base * 1.8],
  p50: [base, base * 2],
  p75: [base * 1.1, base * 2.2],
  p90: [base * 1.2, base * 2.4],
});
const conc = {
  p10: [0.2, 0.3],
  p25: [0.25, 0.35],
  p50: [0.3, 0.4],
  p75: [0.35, 0.45],
  p90: [0.4, 0.5],
};
const way = (base: number) => ({
  wealth: bands(base),
  wealth_real: bands(base * 0.9),
  concentration: conc,
  end: [base * 1.5, base * 2.5, base * 2],
  end_real: [base * 1.4, base * 2.3, base * 1.8],
  stats: { median: base * 2, mean: base * 2.1, p10: base * 1.6, p90: base * 2.4 },
  stats_real: { median: base * 1.8, mean: base * 1.9, p10: base * 1.4, p90: base * 2.2 },
});
const RESULT: EquityWorlds = {
  mode: 'simulate',
  method: 'model',
  years: [1, 2],
  count: 3,
  hold: way(100_000),
  diversify: way(90_000),
  won: 1 / 3,
  won_real: 2 / 3,
  model: {
    series: ['AAPL', 'INDEX', 'FX', 'CPI'],
    mean_pct: [7.5, 7.5, 0.4, 2.5],
    sd_pct: [30, 15, 6, 1],
    correlation: [
      [1, 0.6, 0.1, 0],
      [0.6, 1, 0.2, 0],
      [0.1, 0.2, 1, 0],
      [0, 0, 0, 1],
    ],
  },
  history_from: '2021-03-01',
  history_to: '2026-08-01',
  splice: '2026-11-21',
  first_start: null,
  last_start: null,
  index_symbol: 'SPY',
  seconds: 1,
  warnings: [],
  assumptions: ['Dividends are not modelled: the prices are split-adjusted only'],
  verified: false,
};

const SUMMARY = [
  'deposited',
  'value',
  'proceeds',
  'gross_gain',
  'taxable_gain',
  'tax',
  'net_value',
  'net_gain',
  'deposit_fees',
  'commissions',
  'account_fees',
  'dividend_tax',
  'foreign_tax',
  'net_value_real',
  'inflation_yearly',
];

beforeEach(() => {
  localStorage.clear();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useEquityStore.setState({ ...EQUITY_DEFAULTS, espp: 'AAPL', rsu: 'AAPL', salary: 40_000 });
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('worldsRequest', () => {
  it('sends the plans whose stock is set, with the settings', () => {
    const data = useEquityStore.getState();
    const both = worldsRequest(data, 2026);
    expect(typeof both).not.toBe('string');
    if (typeof both === 'string') return;
    expect(both.espp?.symbol).toBe('AAPL');
    expect(both.rsu?.symbol).toBe('AAPL');
    expect(both).toMatchObject({ mode: 'simulate', runs: 1000, seed: 1, years: 10 });
    expect(both.stock_mean_pct).toBeNull();
    // Each world's own CPI moves its tax tables: none is sent, so a result kept from before DEF9
    // is not stale (review of DEF9).
    expect(both).not.toHaveProperty('assumed_cpi_pct');
    const typed = worldsRequest(
      { ...data, rsu: null, worlds: { ...data.worlds, estimate: false, meanPct: 5, sdPct: 40 } },
      2026,
    );
    if (typeof typed === 'string') throw new Error(typed);
    expect(typed.rsu).toBeUndefined();
    expect([typed.stock_mean_pct, typed.stock_sd_pct]).toEqual([5, 40]);
    expect(worldsRequest({ ...data, espp: null, rsu: null }, 2026)).toMatch(
      /Set the ESPP or the RSU stock/,
    );
  });

  it('reads stored settings field by field, the defaults for a damaged one', () => {
    const read = readEquity({ worlds: { mode: 'history', runs: 5, years: 12, seed: 'x' } });
    expect(read.worlds).toMatchObject({ mode: 'history', runs: 1000, years: 12, seed: 1 });
  });
});

describe('PlannerEquityWorlds', () => {
  it('runs the worlds, shows hold against diversify, and keeps the result', async () => {
    const user = userEvent.setup();
    const sent: unknown[] = [];
    stubApi(
      jobRoutes(
        '/api/planner/equity-worlds/job',
        '/api/planner/equity-worlds/jobs',
        RESULT,
        (init) => {
          sent.push(JSON.parse(init?.body as string));
        },
      ),
    );
    const view = renderWithQuery(<PlannerEquityWorlds />);
    await user.click(screen.getByRole('button', { name: 'Run the worlds' }));
    expect(await screen.findByText('Simulation: 3 worlds, a model')).toBeVisible();
    expect(sent[0]).toMatchObject({ mode: 'simulate', runs: 1000, savings: 0 });
    // Real by default: diversify won in 2 of the 3 worlds.
    expect(screen.getByText('66.67%', { selector: 'dd' })).toBeVisible();
    expect(screen.getByRole('img', { name: 'Hold: wealth' })).toBeVisible();
    expect(screen.getByRole('img', { name: 'Diversify: concentration' })).toBeVisible();
    expect(screen.getByText(/Not verified/)).toBeVisible();
    await user.selectOptions(screen.getByRole('combobox', { name: 'Values' }), 'nominal');
    expect(screen.getByText('33.33%', { selector: 'dd' })).toBeVisible();
    // Kept in the browser: a new view shows it, and marks it stale once a field changes.
    view.unmount();
    renderWithQuery(<PlannerEquityWorlds />);
    expect(screen.getByText('Simulation: 3 worlds, a model')).toBeVisible();
    expect(screen.queryByText(/fields changed/)).not.toBeInTheDocument();
    useEquityStore.getState().updateWorlds({ years: 12 });
    await waitFor(() => {
      expect(screen.getByText(/fields changed/)).toBeVisible();
    });
  });

  it('takes the other savings from the Market plan', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/planner/market': {
        body: {
          summary: { ...Object.fromEntries(SUMMARY.map((k) => [k, 0])), net_value: 123_456.4 },
          deposits: [],
          assets: [],
          path: [],
          warnings: [],
          assumptions: [],
        },
      },
    });
    renderWithQuery(<PlannerEquityWorlds />);
    await user.click(screen.getByRole('button', { name: 'From the Market plan' }));
    await waitFor(() => {
      expect(useEquityStore.getState().worlds.savings).toBe(123_456);
    });
  });

  it('shows Settings’ values first and its concentration line, or none', () => {
    const settle = (changes: object) => {
      useSettingsStore.getState().set({ equity: { ...EQUITY_SETTINGS_DEFAULTS, ...changes } });
    };
    settle({ values: 'nominal', concentration_pct: 20 });
    const view = renderWithQuery(<PlannerEquityWorldsResults result={RESULT} run={0} />);
    expect(screen.getByRole('combobox', { name: 'Values' })).toHaveValue('nominal');
    expect(screen.getAllByText('20.00% of the wealth')).toHaveLength(2);
    view.unmount();
    settle({ concentration_pct: null });
    renderWithQuery(<PlannerEquityWorldsResults result={RESULT} run={0} />);
    expect(screen.queryByText(/of the wealth/)).not.toBeInTheDocument();
  });
});
