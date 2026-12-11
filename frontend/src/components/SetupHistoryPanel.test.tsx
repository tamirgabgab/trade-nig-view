import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { setupHistoryBody } from '../test/setupHistoryBody.ts';
import { DEFAULT_STYLE, type Drawing } from '../drawings/types.ts';
import { SetupHistoryPanel } from './SetupHistoryPanel.tsx';

const DAY = 86_400;
const PLAN: Drawing = {
  id: 'p',
  type: 'trade_plan',
  points: [
    { time: 100 * DAY, price: 100 },
    { time: 120 * DAY, price: 105 },
    { time: 100 * DAY, price: 97.5 },
  ],
  style: DEFAULT_STYLE,
  props: {},
  locked: false,
  hidden: false,
  z: 0,
  created_at: '',
  updated_at: '',
};

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });

let posted: unknown[] = [];

beforeEach(() => {
  posted = [];
  useMyDefaults.setState(useMyDefaults.getInitialState());
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  const bars = Array.from({ length: 200 }, (_, i) => {
    const day = new Date((i + 1) * DAY * 1000).toISOString().slice(0, 10);
    return { time: day, open: 100, high: 101, low: 99, close: 100 };
  });
  useChartDataStore.setState({ data: { bars, decimals: 2 } } as never);
  useDrawingStore.setState({ drawings: [PLAN], selectedId: 'p' });
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/strategies'))
        return Promise.resolve(json({ saved: [], examples: [], python: [] }));
      posted.push(JSON.parse(init?.body as string));
      return Promise.resolve(json(setupHistoryBody()));
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it('asks for a Trade plan drawing first', () => {
  useDrawingStore.setState({ drawings: [], selectedId: null });
  renderWithQuery(<SetupHistoryPanel />);
  expect(screen.getByText(/Draw a Trade plan first/)).toBeInTheDocument();
});

it('runs only on Run and shows the net verdict beside gross', async () => {
  renderWithQuery(<SetupHistoryPanel />);
  expect(posted).toEqual([]);
  fireEvent.change(screen.getByLabelText('Setup'), { target: { value: 'level' } });
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  const card = await screen.findByRole('region', { name: 'Headline' });
  expect(within(card).getByText('Cannot tell yet')).toBeInTheDocument();
  expect(posted).toHaveLength(1);
  expect(posted[0]).toMatchObject({
    symbol: 'AAPL',
    entry: 100,
    target: 105,
    stop: 97.5,
    h: 20,
    setup: { kind: 'level', level: 100 },
    cost_pct: 0.05,
    spread: 'paid',
    settings: { confidence: 0.95 },
  });
  const table = screen.getByRole('table', { name: 'Setup history samples' });
  expect(within(table).getByRole('columnheader', { name: 'R gross' })).toBeInTheDocument();
  expect(within(table).getByRole('columnheader', { name: 'R net' })).toBeInTheDocument();
  expect(screen.getByText(/Survivorship/)).toBeInTheDocument();
  expect(screen.getByText(/Spread not charged/)).toBeInTheDocument();
  expect(screen.queryByText(/borrow is not charged/)).toBeNull(); // a long has none
  // A changed field marks the result as stale until the next Run.
  fireEvent.change(screen.getByLabelText('Spread'), { target: { value: 'off' } });
  expect(screen.getByText(/changed since this Run/)).toBeInTheDocument();
});

it('saves the setup and costs as my default, and follows a reset', async () => {
  renderWithQuery(<SetupHistoryPanel />);
  fireEvent.change(screen.getByLabelText('Setup'), { target: { value: 'strategy' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save as my default' }));
  expect(useMyDefaults.getState().setup_history).toMatchObject({
    setup: 'strategy',
    cost_pct: 0.05,
  });
  fireEvent.click(screen.getByRole('button', { name: 'Reset to app default' }));
  await waitFor(() => {
    expect(useMyDefaults.getState().setup_history).toBeNull();
  });
  // The app's default is the opening range, which daily bars stand in for with the level.
  expect(screen.getByLabelText('Setup')).toHaveValue('level');
  expect(screen.getByRole('option', { name: /Opening-range breakout/ })).toBeDisabled();
});

it('starts the level again from the entry on another symbol', async () => {
  renderWithQuery(<SetupHistoryPanel />);
  fireEvent.change(screen.getByLabelText('Setup'), { target: { value: 'level' } });
  const level = screen.getByLabelText('Level');
  fireEvent.change(level, { target: { value: '90' } });
  fireEvent.blur(level);
  act(() => {
    useChartStore.setState({ symbol: 'SPY' });
  });
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  await screen.findByRole('region', { name: 'Headline' });
  expect(posted[0]).toMatchObject({ symbol: 'SPY', setup: { kind: 'level', level: 100 } });
});

it('closes at my flat-by on intraday bars and keeps the Run for the exit rules (DT2, DT3)', async () => {
  useSettingsStore.setState({
    sessionClock: { k: 2, flat_by: 'time', flat_by_time: '15:30' },
    exits: { target_r: 2, stop_mae_pct: 80, target_mfe_pct: 60, spread_multiple: 3 },
  });
  useSetupRun.setState({ minutes: null, runs: {} });
  renderWithQuery(<SetupHistoryPanel />);
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  await screen.findByRole('region', { name: 'Headline' });
  // Daily bars: no flat-by of mine.
  expect(posted[0]).toMatchObject({ flat_by: null, exit_quantiles: [0.8, 0.6] });
  expect(useSetupRun.getState().runs['p']).toMatchObject({ entry: 100, stop: 97.5 });
  expect(useSetupRun.getState().minutes).toBe(15); // the scan's and Draw the plan's range (DT16, DT-D11)
  act(() => {
    useChartStore.setState({ interval: '5m' });
  });
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  await waitFor(() => {
    expect(posted[1]).toMatchObject({ interval: '5m', flat_by: '15:30' });
  });
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

it('says a short’s borrow is not charged (DT17, A8)', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) =>
      Promise.resolve(
        json(
          url.endsWith('/strategies')
            ? { saved: [], examples: [], python: [] }
            : { ...setupHistoryBody(), side: 'short' },
        ),
      ),
    ),
  );
  renderWithQuery(<SetupHistoryPanel />);
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  expect(await screen.findByText(/A short’s borrow is not charged/)).toBeInTheDocument();
});
