import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';

import { EQUITY_COMPARE_DEFAULTS, equitySweepBody } from '../api/equityCompare.ts';
import {
  sanitizeSweep,
  SWEEP_DEFAULTS,
  SWEEP_PARAMS,
  type EquitySweepResult,
} from '../api/equitySweep.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { EQUITY_DEFAULTS, useEquityStore } from '../store/equityStore.ts';
import { useEquitySweepStore } from '../store/equitySweepStore.ts';
import { useJobStore } from '../store/jobStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { axeViolations } from '../test/axe.ts';
import { jobRoutes, renderWithQuery, stubApi } from '../test/render.tsx';
import { EquityComparePanel } from './EquityComparePanel.tsx';
import { EquitySweepPanel } from './EquitySweepPanel.tsx';

const DAY = 86_400;
const T0 = Date.UTC(2020, 0, 2) / 1000;
const stats = {
  count: 3,
  skipped: 1,
  median: 0.02,
  mean: 0.02,
  p10: -0.004,
  p90: 0.044,
  worst: 1,
  best: 3,
  above_zero: 2 / 3,
  independent: 2,
};
/** t0 swept, held 24 months: the third purchase cannot be sold yet. */
const ONE: EquitySweepResult = {
  symbol: 'AAPL',
  metric: 'espp_vs_regular',
  x_param: 't0',
  y_param: null,
  x: [T0, T0 + 7 * DAY, T0 + 14 * DAY, T0 + 21 * DAY],
  y: [],
  t0: [T0, T0 + 7 * DAY, T0 + 14 * DAY, T0 + 21 * DAY],
  sale: [T0 + 731 * DAY, T0 + 738 * DAY, 0, T0 + 752 * DAY],
  value: [0.02, -0.01, null, 0.05],
  stats,
  edges: [-0.01, 0.02, 0.05],
  counts: [1, 2],
  verified: false,
};
/** The marginal rate across, the vesting up. */
const TWO: EquitySweepResult = {
  ...ONE,
  metric: 'net_rsu',
  x_param: 'marginal',
  y_param: 'vesting',
  x: [0.31, 0.32],
  y: [0, 3],
  t0: [T0, T0, T0, T0],
  sale: [T0 + 731 * DAY, T0 + 731 * DAY, T0 + 731 * DAY, T0 + 731 * DAY],
  value: [0.5, 0.4, 0.49, 0.39],
  stats: { ...stats, count: 4, skipped: 0, independent: null },
};

const keyOf = (settings = useChartStore.getState().equityCompare ?? EQUITY_COMPARE_DEFAULTS) =>
  JSON.stringify(equitySweepBody('AAPL', true, settings));

beforeEach(() => {
  useChartStore.setState({ symbol: 'AAPL', interval: '1D', adjusted: true, equityCompare: null });
  useChartDataStore.setState({ data: null, hoverIndex: null, focus: null });
  useEquityStore.setState(EQUITY_DEFAULTS);
  useStrategyStore.setState({ resultsOpen: false });
  useJobStore.setState({ runs: [] });
  useEquitySweepStore.setState({
    tab: 'compare',
    result: null,
    key: null,
    open: false,
    running: null,
    pct: null,
    error: null,
  });
  stubApi({});
});

function showResult(result: EquitySweepResult) {
  useEquitySweepStore.setState({ result, key: keyOf(), open: true });
  return renderWithQuery(<EquitySweepPanel />);
}

describe('EquitySweepPanel', () => {
  it('states the statistics, the skipped cases and the overlap', () => {
    showResult(ONE);
    const panel = screen.getByRole('region', { name: 'Equity sweep results' });
    expect(panel).toHaveTextContent('Median +2.00%');
    expect(panel).toHaveTextContent('above 0: 66.67%');
    expect(panel).toHaveTextContent('3 of 4 cases (1 skipped');
    expect(panel).toHaveTextContent('about 2 of them');
    // The first run, from no panel state yet, is not stale.
    expect(panel).not.toHaveTextContent('changed since this run');
  });

  it('marks the results stale when a field the sweep reads changes', () => {
    showResult(ONE);
    act(() => {
      useChartStore.getState().setEquityCompare({ discount: 10 });
    });
    expect(screen.getByRole('region', { name: 'Equity sweep results' })).toHaveTextContent(
      'the settings changed since this run',
    );
  });

  it('a case shows on the chart: its purchase and sale, the Compare tab, and stays fresh', () => {
    showResult(ONE);
    fireEvent.click(screen.getByRole('button', { name: /^Best: Bought 2020-01-23/ }));
    const s = useChartStore.getState().equityCompare;
    expect(s?.time).toBe(T0 + 21 * DAY);
    expect(s?.sale_time).toBe(T0 + 752 * DAY);
    expect(useEquitySweepStore.getState().tab).toBe('compare');
    expect(useChartDataStore.getState().focus?.time).toBe('2022-01-23');
    expect(screen.getByRole('region', { name: 'Equity sweep results' })).not.toHaveTextContent(
      'changed since this run',
    );
  });

  it('a skipped case says so, and a date axis still shows the other swept term', () => {
    // t0 across, the marginal rate up: the second purchase cannot be sold.
    const r: EquitySweepResult = {
      ...ONE,
      y_param: 'marginal',
      x: [T0, T0 + 7 * DAY],
      y: [0.35],
      t0: [T0, T0 + 7 * DAY],
      sale: [T0 + 731 * DAY, 0],
      value: [0.02, null],
    };
    showResult(r);
    const heat = screen.getByRole('group', { name: /Purchase day across, Marginal tax/ });
    fireEvent.keyDown(heat, { key: 'ArrowRight' });
    const readout = document.getElementById('equity-sweep-readout');
    expect(readout).toHaveTextContent(/^Bought 2020-01-09 \(35\.00%\): skipped$/);
    fireEvent.keyDown(heat, { key: 'ArrowLeft' });
    expect(readout).toHaveTextContent('Bought 2020-01-02, sold 2022-01-02 (35.00%): +2.00%');
  });

  it('a case is not shown while a replay holds another symbol or interval', () => {
    useChartStore.setState({ symbol: 'MSFT' });
    useReplayStore.setState({ mode: 'on' });
    showResult(ONE);
    fireEvent.click(screen.getByRole('button', { name: /^Best: / }));
    expect(useChartStore.getState().symbol).toBe('MSFT');
    expect(useChartStore.getState().equityCompare).toBeNull();
    useReplayStore.setState({ mode: 'off' });
  });

  it('a bin lists its cases, best first', () => {
    showResult(ONE);
    fireEvent.click(screen.getByRole('button', { name: /^\+2\.00% to \+5\.00%: 2 cases/ }));
    const table = screen.getByRole('table', { name: "The bin's cases" });
    const rows = within(table).getAllByRole('button');
    expect(rows.map((b) => b.textContent)).toEqual([
      'Show: Bought 2020-01-23, sold 2022-01-23: +5.00%',
      'Show: Bought 2020-01-02, sold 2022-01-02: +2.00%',
    ]);
  });

  it('two parameters: the heatmap cursor moves with the arrow keys, Enter shows the case', () => {
    // The panel the run was made from (t0 not swept: it read the panel's purchase day).
    useChartStore.getState().setEquityCompare({
      time: T0,
      sweep: {
        ...SWEEP_DEFAULTS,
        x: SWEEP_PARAMS.marginal.axis,
        y: SWEEP_PARAMS.vesting.axis,
        metric: 'net_rsu',
      },
    });
    showResult(TWO);
    const heat = screen.getByRole('group', { name: /Marginal tax across, Vesting/ });
    fireEvent.pointerMove(heat, { clientX: 0, clientY: 0 });
    fireEvent.keyDown(heat, { key: 'ArrowRight' });
    fireEvent.keyDown(heat, { key: 'ArrowUp' });
    expect(screen.getByText(/^Bought 2020-01-02, sold 2022-01-02 \(32\.00%, 3 mo\)/)).toBeVisible();
    fireEvent.keyDown(heat, { key: 'Enter' });
    const s = useChartStore.getState().equityCompare;
    expect(s).toMatchObject({ marginal_rate: 0.32, vesting: true, vesting_months: 3 });
    // The swept terms are not what the sweep reads: still fresh.
    expect(screen.getByRole('region', { name: 'Equity sweep results' })).not.toHaveTextContent(
      'changed since this run',
    );
  });

  it('shares the results row with the backtest: either one opening closes the other', () => {
    useEquitySweepStore.setState({ result: ONE, key: keyOf() });
    useStrategyStore.setState({ resultsOpen: true });
    act(() => {
      useEquitySweepStore.getState().show(true);
    });
    expect(useStrategyStore.getState().resultsOpen).toBe(false);
    act(() => {
      useStrategyStore.getState().setResultsOpen(true);
    });
    expect(useEquitySweepStore.getState().open).toBe(false);
  });

  it('has no axe violations', async () => {
    const { container } = showResult(ONE);
    expect(await axeViolations(container, 'dark')).toEqual([]);
  });
});

describe('the Sweep tab', () => {
  it('runs the sweep in the background and opens its results', async () => {
    let sent: unknown = null;
    stubApi(
      jobRoutes('/api/planner/equity-sweep/job', '/api/planner/equity-sweep/jobs', ONE, (init) => {
        sent = JSON.parse(init?.body as string);
      }),
    );
    useEquitySweepStore.setState({ tab: 'sweep' });
    renderWithQuery(<EquityComparePanel />);
    fireEvent.click(screen.getByRole('button', { name: 'Run sweep' }));
    await waitFor(() => {
      expect(useEquitySweepStore.getState().open).toBe(true);
    });
    expect(sent).toMatchObject({ symbol: 'AAPL', time: null, sweep: SWEEP_DEFAULTS });
    expect(useEquitySweepStore.getState().result).toEqual(ONE);
    expect(useJobStore.getState().runs).toEqual([]);
  });

  it('a second parameter, and the vesting only for the RSU metrics', () => {
    useEquitySweepStore.setState({ tab: 'sweep' });
    renderWithQuery(<EquityComparePanel />);
    const and = screen.getByRole('combobox', { name: 'And' });
    expect(within(and).getByRole('option', { name: 'Vesting (months)' })).toBeDisabled();
    fireEvent.change(and, { target: { value: 'marginal' } });
    expect(useChartStore.getState().equityCompare?.sweep.y).toEqual({
      param: 'marginal',
      start: 0.31,
      stop: 0.5,
      step: 0.01,
      unit: 'trading',
    });
    expect(screen.getByRole('spinbutton', { name: 'And from %' })).toHaveValue(31);
  });
});

describe('the sweep request', () => {
  it('leaves the terms a swept parameter replaces at a constant', () => {
    const s = {
      ...EQUITY_COMPARE_DEFAULTS,
      time: T0,
      marginal_rate: 0.35,
      vesting: true,
      sweep: {
        ...SWEEP_DEFAULTS,
        x: { param: 'marginal', start: 0.31, stop: 0.4, step: 0.01, unit: 'trading' },
        y: { param: 'holding', start: 1, stop: 48, step: 1, unit: 'trading' },
        sale: T0 + 400 * DAY,
      },
    } as const;
    expect(equitySweepBody('AAPL', true, s)).toMatchObject({
      time: T0,
      marginal_rate: EQUITY_COMPARE_DEFAULTS.marginal_rate,
      vesting_months: 12,
      sweep: { sale: null },
    });
  });

  it("the break-even's p, q and an unread holding do not change the request", () => {
    const s = { ...EQUITY_COMPARE_DEFAULTS, time: T0 };
    const key = (o: Partial<typeof s>, sweep: Partial<typeof s.sweep> = {}) =>
      JSON.stringify(
        equitySweepBody('AAPL', true, { ...s, ...o, sweep: { ...s.sweep, ...sweep } }),
      );
    expect(key({ p: 0.3, q: 0.5 })).toBe(key({}));
    // A sale day replaces the holding.
    expect(key({}, { sale: T0 + 400 * DAY, holding_months: 6 })).toBe(
      key({}, { sale: T0 + 400 * DAY }),
    );
    expect(key({}, { holding_months: 6 })).not.toBe(key({}));
  });

  it('a stored Sweep tab: a field of the wrong kind reads as its default', () => {
    expect(sanitizeSweep(null)).toEqual(SWEEP_DEFAULTS);
    expect(
      sanitizeSweep({
        x: { param: 'holding', step: -1, unit: 'weeks' },
        y: { param: 'nope' },
        holding_months: 500,
        metric: 'winner',
        symbol: 'MSFT',
      }),
    ).toEqual({
      ...SWEEP_DEFAULTS,
      x: { param: 'holding', start: null, stop: null, step: 1, unit: 'trading' },
      metric: 'winner',
      symbol: 'MSFT',
    });
  });
});
