import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSameTimeStore } from '../store/sameTimeStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { setupHistoryBody } from '../test/setupHistoryBody.ts';
import { DEFAULT_STYLE, type Drawing } from '../drawings/types.ts';
import { TradePlanPanel } from './TradePlanPanel.tsx';

const T0 = 1_760_000_400; // a 5m bar's open (UTC s)
const PLAN: Drawing = {
  id: 'p',
  type: 'trade_plan',
  points: [
    { time: T0, price: 100 },
    { time: T0 + 3600, price: 102 },
    { time: T0, price: 99 },
  ],
  style: DEFAULT_STYLE,
  props: {},
  locked: false,
  hidden: false,
  z: 0,
  created_at: '',
  updated_at: '',
};

const SUMMARY = {
  paths: 205,
  p_fill: 1,
  p_target: 0.4,
  p_stop: 0.5,
  p_neither: 0.1,
  p_target_bounds: [0.38, 0.41],
  bars: 6.5,
  ev_r: 0.1,
  ev_return: 0.001,
  loss_r: -1.02,
  kelly: 0.05,
  p_flat: 0,
  flat_fan: null,
};

const PLAN_BODY = {
  symbol: 'AAPL',
  interval: '5m',
  side: 'long',
  h: 12,
  origin_time: T0,
  origin_close: 100,
  sigma: 0.002,
  summary: SUMMARY,
  multiples: [0.5, 1],
  heat: [
    [0.1, null],
    [-0.2, 0.3],
  ],
  reference: 0.33,
  calibration: null,
  actual: null,
  actual_r: null,
  clock: null,
};

const CLOCK = {
  k: 2,
  flat_time: T0 + 7200,
  bars_left: 23,
  recent_from: T0 - 60 * 86_400,
  recent_paths: 40,
  recent: { ...SUMMARY, paths: 40, p_flat: 0.25, flat_fan: [99.1, 100.2, 101.3] },
  recent_why: null,
};

const EXITS = {
  stop: 99,
  target: 102,
  refusals: [],
  spread: { status: 'checked', spread: 0.0004, floor_stop: 99.88, note: null },
  range_high: null,
  range_low: null,
  atr: null,
  flat_by_note: null,
};

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

let urls: URL[] = [];
let exitsBody: unknown = EXITS;

beforeEach(() => {
  useSameTimeStore.setState({ on: false }); // a global store since DT8
  urls = [];
  exitsBody = EXITS;
  useMyDefaults.setState(useMyDefaults.getInitialState());
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useSetupRun.setState({ minutes: null, runs: {} });
  useChartStore.setState({ symbol: 'AAPL', interval: '5m' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  const bars = Array.from({ length: 100 }, (_, i) => ({
    time: T0 - 50 * 300 + i * 300,
    open: 100,
    high: 101,
    low: 99,
    close: 100,
  }));
  useChartDataStore.setState({ data: { bars, decimals: 2 } } as never);
  useDrawingStore.setState({ drawings: [PLAN], selectedId: 'p' });
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) => {
      const url = new URL(input, 'http://x');
      urls.push(url);
      if (url.pathname.endsWith('/trade-plan/exits')) return Promise.resolve(json(exitsBody));
      const clock = url.searchParams.get('same_time') === 'true';
      const summary = clock ? { ...SUMMARY, p_flat: 0.2, flat_fan: [99, 100, 101] } : SUMMARY;
      return Promise.resolve(json({ ...PLAN_BODY, summary, clock: clock ? CLOCK : null }));
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const plans = () => urls.filter((u) => u.pathname.endsWith('/trade-plan'));
const exits = () => urls.filter((u) => u.pathname.endsWith('/trade-plan/exits'));

it('asks nothing new without the session clock or a rule (DT2/DT3 regression)', async () => {
  renderWithQuery(<TradePlanPanel />);
  const table = await screen.findByRole('table', { name: 'Plan chances' });
  expect(plans().at(-1)?.searchParams.has('same_time')).toBe(false);
  expect(within(table).queryByRole('columnheader')).toBeNull();
  expect(within(table).queryByText('Still open at flat-by')).toBeNull();
  expect(
    within(table)
      .getAllByRole('rowheader')
      .map((c) => c.textContent),
  ).toEqual([
    'Entry filled',
    'Target first',
    'Stop first',
    'Neither by bar 12',
    'Mean bars to the exit',
    'Expected result',
    'Loss when stopped',
    'Kelly',
    'Brownian reference',
  ]);
  expect(exits()).toEqual([]);
  expect(screen.getByText(/The stop and target as drawn/)).toBeInTheDocument();
});

it('reads the same time of day: all history beside the recent window, and flat-by', async () => {
  useSettingsStore.setState({
    sessionClock: { k: 3, flat_by: 'time', flat_by_time: '15:30' },
  });
  renderWithQuery(<TradePlanPanel />);
  fireEvent.click(await screen.findByRole('checkbox', { name: /Same time of day/ }));
  await waitFor(() => {
    expect(plans().at(-1)?.searchParams.get('same_time')).toBe('true');
  });
  const query = plans().at(-1)?.searchParams;
  expect(query?.get('k')).toBe('3');
  expect(query?.get('flat_by')).toBe('15:30');
  expect(query?.get('recent_days')).toBe('60');
  const table = await screen.findByRole('table', { name: 'Plan chances' });
  await within(table).findByRole('columnheader', { name: 'All history' });
  const open = within(table).getByRole('row', { name: /Still open at flat-by/ });
  expect(
    within(open)
      .getAllByRole('cell')
      .map((c) => c.textContent),
  ).toEqual(['20.00%', '25.00%']);
  const median = within(table).getByRole('row', { name: /Price at flat-by, median/ });
  expect(
    within(median)
      .getAllByRole('cell')
      .map((c) => c.textContent),
  ).toEqual(['100.00 (0.00%)', '100.20 (+0.20%)']); // prices and % from the entry (DT17)
  expect(screen.getByText(/within ±2 bars/)).toBeInTheDocument();
  expect(
    within(table).getByRole('rowheader', { name: 'Neither by bar 12 or flat-by' }),
  ).toBeInTheDocument();
});

it('keeps the clock off on daily bars', async () => {
  useChartStore.setState({ interval: '1D' });
  renderWithQuery(<TradePlanPanel />);
  const box = await screen.findByRole('checkbox', { name: /Same time of day/ });
  expect(box).toBeDisabled();
  expect(box).toHaveAccessibleName('Same time of day (intraday bars only)');
  expect(screen.getByRole('option', { name: /Opening range: mid/ })).toBeDisabled();
});

it('applies a % stop and its R target to the drawing once', async () => {
  exitsBody = { ...EXITS, stop: 98.5, target: 103 };
  renderWithQuery(<TradePlanPanel />);
  fireEvent.change(await screen.findByLabelText('Stop rule'), { target: { value: 'percent' } });
  const apply = await screen.findByRole('button', { name: 'Apply to the drawing' });
  const query = exits().at(-1)?.searchParams;
  expect(query?.get('rule')).toBe('percent');
  expect(query?.get('percent')).toBe('1');
  expect(query?.get('target_r')).toBe('2');
  expect(query?.get('spread_multiple')).toBe('3');
  expect(query?.has('flat_by')).toBe(false);
  expect(screen.getByText(/Stop 98.50, target 103.00/)).toBeInTheDocument();
  expect(screen.getByText(/a stop at 99.88 or beyond passes/)).toBeInTheDocument();
  await waitFor(() => {
    expect(apply).toBeEnabled();
  });
  act(() => {
    fireEvent.click(apply);
  });
  const points = useDrawingStore.getState().drawings[0]?.points;
  expect(points).toEqual([
    { time: T0, price: 100 },
    { time: T0 + 3600, price: 103 },
    { time: T0, price: 98.5 },
  ]);
  expect(screen.getByText(/A plan, not a guarantee/)).toBeInTheDocument();
});

it('says flat-by is not checked off the modelled calendars (DT17, A11)', async () => {
  exitsBody = { ...EXITS, flat_by_note: 'Flat-by not checked: the clock reads …, not X.TA' };
  renderWithQuery(<TradePlanPanel />);
  fireEvent.change(await screen.findByLabelText('Stop rule'), { target: { value: 'percent' } });
  expect(await screen.findByText(/Flat-by not checked: the clock reads/)).toBeInTheDocument();
});

it('shows every refusal with its fix and does not apply', async () => {
  exitsBody = {
    ...EXITS,
    refusals: [
      { code: 'inside_spread', reason: 'The stop is too close.', fix: 'Move it to the floor.' },
    ],
  };
  renderWithQuery(<TradePlanPanel />);
  fireEvent.change(await screen.findByLabelText('Stop rule'), { target: { value: 'atr' } });
  const alert = await screen.findByRole('alert', { name: 'Why it cannot be applied' });
  expect(alert).toHaveTextContent('The stop is too close. Move it to the floor.');
  expect(screen.getByRole('button', { name: 'Apply to the drawing' })).toBeDisabled();
});

it('reads the stop and target from the History tab’s Run, in that Run’s R', async () => {
  renderWithQuery(<TradePlanPanel />);
  fireEvent.change(await screen.findByLabelText('Stop rule'), { target: { value: 'mae' } });
  expect(screen.getByText(/Run the History tab first/)).toBeInTheDocument();
  expect(exits()).toEqual([]);
  act(() => {
    // The Run's drawing risked 2 (stop at 98): MAE 0.7R -> 98.6, MFE 0.8R -> 101.6.
    useSetupRun.getState().setRun('p', {
      symbol: 'AAPL',
      interval: '5m',
      entry: 100,
      stop: 98,
      target: 102,
      levels: setupHistoryBody().exit_levels,
    });
  });
  await screen.findByRole('button', { name: 'Apply to the drawing' });
  const query = exits().at(-1)?.searchParams;
  expect(query?.get('rule')).toBe('price');
  expect(Number(query?.get('price'))).toBeCloseTo(98.6, 9);
  expect(Number(query?.get('target_price'))).toBeCloseTo(101.6, 9);
  expect(query?.has('target_r')).toBe(false);
  expect(screen.getByText(/in-sample/)).toHaveTextContent('MAE at 90.00% (0.70R)');
});

it('offers the exit rules when the plan is refused, and no Apply before the inputs settle', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) => {
      const url = new URL(input, 'http://x');
      urls.push(url);
      if (url.pathname.endsWith('/trade-plan/exits')) return Promise.resolve(json(EXITS));
      return Promise.resolve(
        new Response(JSON.stringify({ title: 'Invalid plan', detail: 'too few paths' }), {
          status: 422,
          headers: { 'Content-Type': 'application/problem+json' },
        }),
      );
    }),
  );
  renderWithQuery(<TradePlanPanel />);
  await screen.findByText(/No plan/);
  fireEvent.change(screen.getByLabelText('Stop rule'), { target: { value: 'percent' } });
  const apply = await screen.findByRole('button', { name: 'Apply to the drawing' });
  await waitFor(() => {
    expect(apply).toBeEnabled();
  });
  // A new distance: the 300 ms old answer stays on screen, but Apply waits for the new one.
  const distance = screen.getByLabelText('Stop distance %');
  fireEvent.change(distance, { target: { value: '2' } });
  fireEvent.blur(distance);
  expect(screen.getByRole('button', { name: 'Apply to the drawing' })).toBeDisabled();
});
