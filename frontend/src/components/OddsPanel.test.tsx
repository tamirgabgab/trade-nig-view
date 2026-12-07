import { act, fireEvent, screen, within } from '@testing-library/react';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { oddsBody } from '../test/oddsBody.ts';
import { renderWithQuery } from '../test/render.tsx';
import { DEFAULT_STYLE, type Drawing } from '../drawings/types.ts';
import { ODDS_DEFAULTS } from './oddsView.ts';
import { OddsPanel } from './OddsPanel.tsx';
import { WHY_DEFAULTS } from './whyView.ts';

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
let body = oddsBody();

beforeEach(() => {
  posted = [];
  body = oddsBody();
  useSettingsStore.setState({ probabilities: ODDS_DEFAULTS, why: WHY_DEFAULTS });
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  const bars = Array.from({ length: 200 }, (_, i) => {
    const day = new Date((i + 1) * DAY * 1000).toISOString().slice(0, 10);
    return { time: day, open: 100, high: 101, low: 99, close: 100 };
  });
  useChartDataStore.setState({ data: { bars, decimals: 2 } } as never);
  useDrawingStore.setState({ drawings: [PLAN], selectedId: 'p' });
  useSetupRun.setState({ setup: { kind: 'level', minutes: 30, level: 100, strategy: null } });
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url.includes('/accounts/models/'))
        return Promise.resolve(
          json(url.endsWith('/day') ? [{ name: 'gap model', edge: true, side: 'long' }] : []),
        );
      posted.push(JSON.parse(init?.body as string));
      return Promise.resolve(json(body));
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it('asks for a Trade plan drawing first', () => {
  useDrawingStore.setState({ drawings: [], selectedId: null });
  renderWithQuery(<OddsPanel />);
  expect(screen.getByText(/Draw a Trade plan first/)).toBeInTheDocument();
});

it('runs on Run with the History setup, a chosen model and the settings', async () => {
  renderWithQuery(<OddsPanel />);
  expect(screen.getByText(/Close crosses a level/)).toBeInTheDocument();
  const select = screen.getByLabelText('Meta-label model');
  await screen.findByRole('option', { name: 'gap model' });
  fireEvent.change(select, { target: { value: 'gap model' } });
  expect(posted).toEqual([]);
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  await screen.findByRole('region', { name: 'Headline' });
  expect(posted).toHaveLength(1);
  expect(posted[0]).toMatchObject({
    symbol: 'AAPL',
    entry: 100,
    target: 105,
    stop: 97.5,
    h: 20,
    setup: { kind: 'level', level: 100 },
    meta_model: 'gap model',
    settings: { coverage_low: 0.8, coverage_high: 0.9, calibration: 'auto' },
    what_if: WHY_DEFAULTS,
  });
});

it('shows a model that does not beat the constant as such, with every Brier', async () => {
  renderWithQuery(<OddsPanel />);
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  const card = await screen.findByRole('region', { name: 'Headline' });
  expect(within(card).getByText('Does not beat the constant')).toBeInTheDocument();
  expect(within(card).getByText('34.12%')).toBeInTheDocument();
  expect(within(card).getByText(/no better than the base rate/)).toBeInTheDocument();
  const brier = screen.getByRole('table', { name: 'Odds Brier scores' });
  expect(within(brier).getByRole('row', { name: /Combined 0.223/ })).toBeInTheDocument();
  expect(
    within(brier).getByRole('row', { name: /Constant \(the base rate\) 0.221/ }),
  ).toBeInTheDocument();
  const sources = screen.getByRole('table', { name: 'Odds sources' });
  expect(
    within(sources).getByText('Weight 0: adds nothing: removed: adds nothing in training'),
  ).toBeInTheDocument();
  expect(within(sources).getByText('0.01, −0.05')).toBeInTheDocument();
  expect(within(sources).getByText('Left out: intraday bars only')).toBeInTheDocument();
  expect(screen.getByRole('img', { name: /Reliability/ })).toBeInTheDocument();
});

it('shows the measured coverage beside the stated one, and no range when too few', async () => {
  renderWithQuery(<OddsPanel />);
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  const ranges = await screen.findByRole('table', { name: 'Odds ranges' });
  expect(within(ranges).getByText('80.12% of 4,000')).toBeInTheDocument();
  expect(within(ranges).getByText('93.88 to 106.12')).toBeInTheDocument();
  expect(within(ranges).getByText('Not enough yet (40 of 100 residuals)')).toBeInTheDocument();
  expect(within(ranges).getByText('not tested yet')).toBeInTheDocument();
});

it('says why there is no probability, with no number', async () => {
  body = oddsBody({
    p: null,
    p_raw: null,
    why: 'Not enough yet (12 of 50 events)',
    brier: null,
    brier_constant: null,
    skill: null,
    beats_constant: null,
    scored: 0,
    reliability: [],
  });
  renderWithQuery(<OddsPanel />);
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  const card = await screen.findByRole('region', { name: 'Headline' });
  expect(within(card).getByText('Not enough yet')).toBeInTheDocument();
  expect(within(card).getByText('Not enough yet (12 of 50 events)')).toBeInTheDocument();
  expect(within(card).getAllByText('—').length).toBeGreaterThan(0); // the key and the Briers
  expect(screen.queryByRole('img', { name: /Reliability/ })).toBeNull();
});

it('marks a result stale once the settings change', async () => {
  renderWithQuery(<OddsPanel />);
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  await screen.findByRole('region', { name: 'Headline' });
  const knobs = useSettingsStore.getState().probabilities;
  act(() => {
    useSettingsStore.setState({ probabilities: { ...knobs, calibration: 'platt' } });
  });
  expect(screen.getByRole('status')).toHaveTextContent(/changed since this Run/);
});

it('sends no setup while the History form has a strategy setup with none picked', async () => {
  useSetupRun.setState({ setup: { kind: 'strategy', minutes: 30, level: null, strategy: null } });
  renderWithQuery(<OddsPanel />);
  expect(screen.getByText(/none \(no strategy picked\)/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
  await screen.findByRole('region', { name: 'Headline' });
  expect(posted[0]).toMatchObject({ setup: null });
});
