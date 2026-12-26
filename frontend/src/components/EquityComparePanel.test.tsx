import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';

import {
  EQUITY_COMPARE_DEFAULTS,
  equityCompareBody,
  sanitizeEquityCompare,
  type EquityCompareResult,
} from '../api/equityCompare.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { EQUITY_DEFAULTS, useEquityStore } from '../store/equityStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { INDICATORS, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { EquityComparePanel } from './EquityComparePanel.tsx';

const T0 = Date.UTC(2024, 2, 1) / 1000;
const DAY = 86_400;
const buyer = (cost: number, value: number[], net: number[]) => ({
  shares: 1,
  cost,
  value,
  gross: value.map((v) => v - cost),
  net,
  gross_pct: value.map((v) => (v - cost) / cost),
  net_pct: net.map((v) => v / cost),
  annual_gross: [null, null],
  annual_net: [null, 0.5],
});
const RESULT: EquityCompareResult = {
  time: [T0, T0 + 40 * DAY],
  t0: T0,
  days: [0, 40],
  r0: 100,
  e0: 85,
  w: 15,
  a: 90,
  lookback_start: T0 - 183 * DAY,
  min_time: T0,
  min_price: 100,
  capital_time: T0 + 731 * DAY,
  rsu_capital_time: T0 + 731 * DAY,
  vest_time: null,
  regular: buyer(100, [100, 120], [0, 15]),
  espp: buyer(85, [100, 120], [7.95, 18.55]),
  rsu: { ...buyer(0, [100, 120], [53, 63.6]), annual_net: [null, null] },
  regular_breakeven: { gross: 100, net_before: 100, net_after: 100 },
  espp_breakeven: { gross: 85, net_before: 85, net_after: 85 },
  rsu_breakeven: { gross: 90, net_before: 169.81, net_after: 120 },
  verified: false,
};

let sent: unknown = null;
beforeEach(() => {
  sent = null;
  useChartStore.setState({ symbol: 'AAPL', interval: '1D', adjusted: true, equityCompare: null });
  useChartDataStore.setState({ data: null, hoverIndex: null });
  useUiStore.setState({ equityPick: false });
  useEquityStore.setState(EQUITY_DEFAULTS);
  useIndicatorStore.setState({ instances: [], seq: 0 });
  stubApi({
    '/api/planner/equity-compare': (_url, init) => {
      sent = JSON.parse(init?.body as string);
      return jsonResponse(RESULT);
    },
    '/api/planner/income-tax': { body: { ...TAX, marginal: 0.35 } },
    '/api/indicators': { body: [{ ...INDICATORS[0], id: 'espp_price', params: [] }] },
  });
});

const TAX = {
  year: 2026,
  assumed: false,
  income: 1,
  surtax: 0,
  insurance: 1,
  total: 2,
  net: 3,
  marginal: 0.35,
  verified: false,
};

describe('EquityComparePanel', () => {
  it('starts with Pick on chart, which waits for a click on the chart', () => {
    renderWithQuery(<EquityComparePanel />);
    expect(screen.getByText(/Pick the purchase day on the chart/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Pick on chart' }));
    expect(useUiStore.getState().equityPick).toBe(true);
    expect(screen.getByRole('status')).toHaveTextContent('Esc cancels');
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(useUiStore.getState().equityPick).toBe(false);
  });

  it('shows the card at the last bar and sends the panel terms', async () => {
    useChartStore.getState().setEquityCompare({ time: T0 });
    renderWithQuery(<EquityComparePanel />);
    const card = await screen.findByRole('table', { name: 'The three buyers' });
    expect(within(card).getByRole('row', { name: /^Cost/ })).toHaveTextContent(
      'Cost100.0085.000.00',
    );
    expect(within(card).getByRole('row', { name: /^Net %/ })).toHaveTextContent('15.00%');
    expect(screen.getByText(/40 days held/)).toBeInTheDocument();
    expect(screen.getByText(/Tax track: before the 24 months \(until 2026-03-02\)/)).toBeVisible();
    expect(screen.getByText(/ESPP ahead by 3.55/)).toBeVisible();
    expect(screen.getByText(/An estimate, not tax advice/)).toBeVisible();
    expect(sent).toMatchObject({ symbol: 'AAPL', time: T0, vesting_months: null, amount: null });
    fireEvent.click(screen.getByRole('button', { name: 'Clear' }));
    expect(useChartStore.getState().equityCompare).toBeNull();
  });

  it('follows the chart: its last bar in a replay, the purchase day before it', async () => {
    const bar = (time: string) => ({ time, open: 1, high: 1, low: 1, close: 1, volume: 1 });
    const data = { decimals: 2, hasVolume: true, views: [], gaps: [] };
    useChartDataStore.setState({ data: { ...data, bars: [bar('2024-02-01'), bar('2024-03-01')] } });
    useChartStore.getState().setEquityCompare({ time: T0 });
    renderWithQuery(<EquityComparePanel />);
    expect(await screen.findByText(/2024-03-01: 0 days held/)).toBeVisible();
    act(() => {
      useChartDataStore.setState({ hoverIndex: 0 });
    });
    expect(screen.getByText(/2024-03-01: 0 days held/)).toBeVisible();
  });

  it("reads a sweep case's sale bar while nothing is hovered (ES3c)", async () => {
    const bar = (time: string) => ({ time, open: 1, high: 1, low: 1, close: 1, volume: 1 });
    const data = { decimals: 2, hasVolume: true, views: [], gaps: [] };
    useChartDataStore.setState({ data: { ...data, bars: [bar('2024-03-01'), bar('2024-05-01')] } });
    useChartStore.getState().setEquityCompare({ time: T0, sale_time: T0 });
    renderWithQuery(<EquityComparePanel />);
    expect(await screen.findByText(/2024-03-01: 0 days held/)).toBeVisible();
    act(() => {
      useChartDataStore.setState({ hoverIndex: 1 });
    });
    expect(screen.getByText(/40 days held/)).toBeVisible();
  });

  it('writes the marginal rate from the salary, and adds the indicator with the panel terms', async () => {
    useChartStore.getState().setEquityCompare({ time: T0, discount: 10 });
    renderWithQuery(<EquityComparePanel />);
    expect(screen.getByRole('button', { name: 'From my salary' })).toBeDisabled();
    useEquityStore.setState({ salary: 20_000 });
    fireEvent.click(await screen.findByRole('button', { name: 'From my salary' }));
    await waitFor(() => {
      expect(useChartStore.getState().equityCompare?.marginal_rate).toBe(0.35);
    });
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Add to chart' })).toBeEnabled();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add to chart' }));
    expect(useIndicatorStore.getState().instances[0]).toMatchObject({
      id: 'espp_price',
      params: { discount: 10, lookback_months: 6, rsu_line: true },
    });
  });
});

describe('the stored panel state', () => {
  it('reads a field out of bounds or of the wrong kind as its default', () => {
    expect(sanitizeEquityCompare('x')).toBeNull();
    expect(sanitizeEquityCompare({ time: -1, discount: 80, unit: 'yen', net: 'no', q: 2 })).toEqual(
      { ...EQUITY_COMPARE_DEFAULTS, q: 2 },
    );
  });

  it('sends the vesting and the amount only when switched on', () => {
    const settings = { ...EQUITY_COMPARE_DEFAULTS, time: T0, vesting_months: 6, amount: 500 };
    const q = { symbol: 'AAPL', interval: '1D', adjusted: true, extended: false, settings };
    expect(equityCompareBody(q)).toMatchObject({ vesting_months: null, amount: null });
    const on = { ...q, settings: { ...settings, vesting: true, same_amount: true } };
    expect(equityCompareBody(on)).toMatchObject({ vesting_months: 6, amount: 500 });
  });
});
