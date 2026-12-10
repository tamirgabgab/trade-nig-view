import { act, fireEvent, screen, within } from '@testing-library/react';

import { DEFAULT_STYLE, type Drawing } from '../drawings/types.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSameTimeStore } from '../store/sameTimeStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { sizeBody } from '../test/sizeBody.ts';
import { SizeCheckPanel } from './SizeCheckPanel.tsx';
import { SIZING_DEFAULTS } from './sizingView.ts';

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

let sized: unknown[] = [];
let entries: unknown[] = [];
let answer = sizeBody();

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  sized = [];
  entries = [];
  answer = sizeBody();
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  useChartDataStore.setState({ data: { bars: [], decimals: 2 } } as never);
  useDrawingStore.setState({ drawings: [PLAN], selectedId: 'p' });
  useSettingsStore.setState({ sizing: SIZING_DEFAULTS });
  useSetupRun.setState({ runs: {} });
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/accounts')) return Promise.resolve(json([]));
      if (url.endsWith('/day-entries') && init?.method === 'POST') {
        entries.push(JSON.parse(init.body as string));
        return Promise.resolve(
          json({ id: 'abc', time: 0, day: '2026-11-20', ...(entries[0] as object) }),
        );
      }
      if (url.endsWith('/day-entries')) return Promise.resolve(json([]));
      sized.push(JSON.parse(init?.body as string));
      return Promise.resolve(json(answer));
    }),
  );
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it('asks for a Trade plan drawing first', () => {
  useDrawingStore.setState({ drawings: [], selectedId: null });
  renderWithQuery(<SizeCheckPanel />);
  expect(screen.getByText(/Draw a Trade plan first/)).toBeInTheDocument();
});

it('sizes the drawing, marks the binding limit and shows the price’s age', async () => {
  renderWithQuery(<SizeCheckPanel />);
  const table = await screen.findByRole('table', { name: 'Sizing limits' });
  expect(sized[0]).toMatchObject({
    symbol: 'AAPL',
    entry: 100,
    stop: 97.5,
    target: 105,
    immediate: true,
    model: false,
    edge: null,
    account_id: null,
  });
  const binding = within(table).getByRole('row', { name: /Evidence ladder \(binding\)/ });
  expect(binding).toHaveAttribute('aria-current', 'true');
  expect(within(table).getByRole('row', { name: /Kelly/ })).toHaveTextContent('Not computed');
  expect(screen.getByText(/IEX live minute, 30 s old/)).toBeInTheDocument();
  expect(screen.getByLabelText('Size')).toHaveTextContent('(a plan, not a guarantee)');
  expect(screen.getByText('PASS')).toBeInTheDocument();
});

it('sends the History Run’s numbers only for the drawing it ran on', async () => {
  const edge = { target: 60, stop: 40, neither: 5, low: 0.5, high: 0.7, win: 2, loss: -1,
                 recent_target: 8, recent_stop: 6 }; // prettier-ignore
  useSetupRun.setState({
    runs: {
      p: {
        symbol: 'AAPL',
        interval: '1D',
        entry: 100,
        stop: 97.5,
        target: 105,
        levels: [] as never,
        edge,
      },
    },
  });
  renderWithQuery(<SizeCheckPanel />);
  await screen.findByRole('table', { name: 'Sizing limits' });
  expect(sized[0]).toMatchObject({ edge });
});

it('shows a BLOCK with every reason and its fix, and will not add it', async () => {
  answer = sizeBody({
    check: {
      passed: false,
      exit: false,
      loss: 30,
      day_risk: 330,
      correlated: 30,
      reasons: [
        { code: 'day_risk', block: true, text: 'Today’s risk would be $330.', fix: 'Take fewer.' },
        { code: 'window_unchecked', block: false, text: 'No window here.', fix: 'Check it.' },
      ],
    },
  });
  renderWithQuery(<SizeCheckPanel />);
  expect(await screen.findByText('BLOCK')).toBeInTheDocument();
  const check = screen.getByLabelText('Pre-trade check');
  expect(within(check).getByText(/Today’s risk would be/)).toHaveTextContent('Blocks:');
  expect(within(check).getByText(/Fix: Take fewer/)).toBeInTheDocument();
  expect(within(check).getByText(/No window here/)).toHaveTextContent('Warning:');
  expect(screen.getByRole('button', { name: 'Add to today’s entries' })).toBeDisabled();
});

it('adds a passed ticket to today’s entries only after a confirm', async () => {
  renderWithQuery(<SizeCheckPanel />);
  const add = await screen.findByRole('button', { name: 'Add to today’s entries' });
  fireEvent.click(add);
  expect(entries).toEqual([]);
  const confirm = screen.getByRole('group', { name: 'Confirm the entry' });
  await act(async () => {
    fireEvent.click(within(confirm).getByRole('button', { name: 'Add it' }));
    await Promise.resolve();
  });
  expect(entries).toEqual([{ symbol: 'AAPL', side: 'long', entry: 100, stop: 97.5, units: 12 }]);
});

it('sends the drawn trade’s span for the earnings check (DT8), flat-by with Same time', async () => {
  const bars = Array.from({ length: 30 }, (_, i) => ({ time: (95 + i) * DAY }));
  useChartDataStore.setState({ data: { bars, decimals: 2 } } as never);
  renderWithQuery(<SizeCheckPanel />);
  await screen.findByRole('table', { name: 'Sizing limits' });
  expect(sized[0]).toMatchObject({
    trade: { interval: '1D', entry_time: 100 * DAY, bars: 20, flat_by: null },
  });
  act(() => {
    useChartStore.setState({ interval: '5m' });
    useSameTimeStore.setState({ on: true });
  });
  await act(() => vi.advanceTimersByTimeAsync(400));
  expect(sized.at(-1)).toMatchObject({ trade: { interval: '5m', flat_by: 'close' } });
  useSameTimeStore.setState({ on: false });
});

it('does not ask for a fresh price on a replay', async () => {
  useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '1970-04-10' as never });
  renderWithQuery(<SizeCheckPanel />);
  await screen.findByRole('table', { name: 'Sizing limits' });
  expect(sized[0]).toMatchObject({ immediate: false });
  expect(screen.getByLabelText('Enter now, at the market')).toBeDisabled();
});

it('closes an open confirm when the drawing moves', async () => {
  renderWithQuery(<SizeCheckPanel />);
  fireEvent.click(await screen.findByRole('button', { name: 'Add to today’s entries' }));
  expect(screen.getByRole('group', { name: 'Confirm the entry' })).toBeInTheDocument();
  const points = [PLAN.points[0], PLAN.points[1], { time: 100 * DAY, price: 97 }];
  act(() => {
    useDrawingStore.setState({ drawings: [{ ...PLAN, points } as Drawing] });
  });
  await act(async () => {
    await vi.advanceTimersByTimeAsync(400);
  });
  expect(screen.queryByRole('group', { name: 'Confirm the entry' })).not.toBeInTheDocument();
});

it('says when a resting order’s price is already past', async () => {
  renderWithQuery(<SizeCheckPanel />);
  fireEvent.click(await screen.findByLabelText('Enter now, at the market'));
  // a long at 100 and the last price 99.5: a limit buy would fill at once
  expect(await screen.findByText(/already past it/)).toBeInTheDocument();
});

it('says a trade closed today is in the day’s risk, not the correlated bet', async () => {
  answer = sizeBody({
    counted: [
      {
        symbol: 'MSFT',
        side: 'long',
        loss: 90,
        today: true,
        source: 'account',
        no_stop: false,
        rho: 0.8,
        closed: true,
      },
    ],
  });
  renderWithQuery(<SizeCheckPanel />);
  const line = await screen.findByText(/Counted: MSFT long/);
  expect(line).toHaveTextContent('(closed today: in the day’s risk, not the correlated bet)');
  expect(line).not.toHaveTextContent('ρ');
});

it('says an unmeasured correlation is counted whole (DT16, DT-D6)', async () => {
  answer = sizeBody({
    counted: [
      {
        symbol: 'NEW',
        side: 'short',
        loss: 40,
        today: false,
        source: 'account',
        no_stop: false,
        rho: null,
        closed: false,
      },
    ],
  });
  renderWithQuery(<SizeCheckPanel />);
  const line = await screen.findByText(/Counted: NEW short/);
  expect(line).toHaveTextContent('ρ not measured (under 20 common days): counted whole');
});
