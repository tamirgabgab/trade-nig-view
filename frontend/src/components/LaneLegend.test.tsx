import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Lanes } from '../api/lanes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { engines, liveEngine } from '../test/fakeChartEngine.ts';
import {
  AAPL_BARS,
  barsBody,
  jsonResponse,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { ChartArea } from './ChartArea.tsx';
import { openRowLanes, openWatcherLanes } from './openLanes.ts';
import { barsRead, laneView } from './useLogicLanes.ts';

vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'));

const WATCHER = {
  ...PRICE_ALERT,
  id: 'w1',
  title: 'Dip',
  rule: { kind: 'watcher', interval: '1D', filters: { groups: [] } },
};

const lane = (id: number, label: string, states: string, extra: object = {}) => ({
  id,
  depth: id === 0 ? 0 : 1,
  label,
  folds: false,
  open: false,
  states,
  left: null,
  right: null,
  kind: 'number' as const,
  ...extra,
});

const LANES = {
  time: ['2026-11-18', '2026-11-19', '2026-11-20'],
  closed: 2,
  adjusted: true,
  extended: false,
  lanes: [
    lane(0, 'Rule', '011'),
    lane(1, 'any of', '011', { folds: true, open: true }),
    lane(2, 'RSI 14 < 45', '-10', { left: [null, 40, 56.2], right: [null, 45, 45] }),
  ],
  more: 3,
  marks: [{ at: 1, kind: 'swallowed', text: 'Not fired: re-arm, 1 of 3 false bars in a row' }],
} satisfies Lanes;

const asked: { toggled: number[]; symbol: string; start: number; end: number }[] = [];

function stub(lanes: Lanes = LANES, alerts: unknown[] = [WATCHER]) {
  asked.length = 0;
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/bars': (url) =>
      jsonResponse(
        barsBody(
          url.searchParams.get('symbol') ?? '',
          url.searchParams.get('interval') ?? '',
          AAPL_BARS,
        ),
      ),
    '/api/alerts': { body: alertsBody(1, [], alerts) },
    '/api/lanes': (_url, init) => {
      asked.push(JSON.parse(init?.body as string) as (typeof asked)[number]);
      return jsonResponse(lanes);
    },
  });
}

/** The chart with the watcher's lanes open and its pane laid out. */
async function analyzer() {
  useLaneStore.getState().open({ kind: 'watcher', alertId: 'w1' });
  renderWithQuery(<ChartArea />);
  await waitFor(() => {
    expect(liveEngine().lines.some((l) => l.group === 'lanes')).toBe(true);
  });
  act(() => {
    liveEngine().layoutPanes({ lanes: 300, 'lanes:bottom': 440 });
  });
  return screen.getByRole('region', { name: 'Logic analyzer' });
}

const rows = (region: HTMLElement) =>
  [...region.querySelectorAll('[data-lane]')].map((li) => li.textContent);

beforeEach(() => {
  engines.length = 0;
  localStorage.clear();
  useChartStore.setState(useChartStore.getInitialState());
  useLaneStore.setState(useLaneStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('the Logic analyzer (LK9)', () => {
  it('shows a row beside each lane with its state and values on the bar, and why it did not fire', async () => {
    stub();
    const region = await analyzer();
    await waitFor(() => {
      expect(rows(region)).toEqual(['1Rule', '1any of', '0RSI 14 < 45(56.20 / 45.00)']);
    });
    expect(region).toHaveTextContent('Dip1D bars, adjusted▲ in the log');
    expect(region).toHaveTextContent('+ 3 more lanes: fold a group');
    expect(asked[0]).toMatchObject({ symbol: 'AAPL', toggled: [] });
    expect(liveEngine().lanes).toEqual({
      lanes: ['011', '011', '-10'],
      marks: [{ at: 1, kind: 'swallowed' }],
      forming: 2,
      rows: 5, // three lanes, the marks and the note
    });

    act(() => {
      liveEngine().hover(1);
    });
    expect(region).toHaveTextContent('× Not fired: re-arm, 1 of 3 false bars in a row');
    act(() => {
      liveEngine().hover(0);
    });
    expect(rows(region)).toEqual(['0Rule', '0any of', '–RSI 14 < 45']);
  });

  it('asks again with a folded group, and closes', async () => {
    stub();
    const user = userEvent.setup();
    const region = await analyzer();
    await user.click(await within(region).findByRole('button', { name: /any of/ }));
    await waitFor(() => {
      expect(asked.at(-1)?.toggled).toEqual([1]);
    });
    expect(rows(region)).toHaveLength(3); // the old lanes until the new are in
    await user.click(within(region).getByRole('button', { name: 'Close the Logic analyzer' }));
    expect(screen.queryByRole('region', { name: 'Logic analyzer' })).not.toBeInTheDocument();
    expect(liveEngine().lanes).toBeNull();
    expect(liveEngine().lines).toEqual([]);
  });

  it('on another interval says so and offers the watcher’s', async () => {
    stub();
    useChartStore.setState({ interval: '1W' });
    const user = userEvent.setup();
    const region = await analyzer();
    expect(region).toHaveTextContent('It reads 1D bars; this chart shows 1W.');
    expect(asked).toEqual([]);
    const drawn = liveEngine().lineCalls.length;
    await user.click(within(region).getByRole('button', { name: 'Show 1D bars' }));
    expect(useChartStore.getState().interval).toBe('1D');
    await waitFor(() => {
      expect(rows(region)).toHaveLength(3);
    });
    // Its pane stays while the new bars load.
    expect(
      liveEngine()
        .lineCalls.slice(drawn)
        .every((lines) => lines.length === 1),
    ).toBe(true);
  });

  it('says when the chart’s bars are adjusted otherwise, and matches them', async () => {
    stub({ ...LANES, adjusted: false });
    const user = userEvent.setup();
    const region = await analyzer();
    await waitFor(() => {
      expect(region).toHaveTextContent('1D bars, not adjusted (the chart is adjusted)');
    });
    await user.click(within(region).getByRole('button', { name: 'Match its bars' }));
    expect(useChartStore.getState().adjusted).toBe(false);
  });

  it('says that a watcher was deleted', async () => {
    stub(LANES, []);
    const region = await analyzer();
    expect(region).toHaveTextContent('This watcher was deleted.');
    expect(asked).toEqual([]);
  });

  it('lines the lanes up with the bars by time: a bar the rule does not have stays blank', () => {
    // The chart's bars: one the rule lacks, then its second and third.
    expect(laneView(LANES, [undefined, 1, 2])).toMatchObject({
      lanes: [' 11', ' 11', ' 10'],
      marks: [{ at: 1, kind: 'swallowed' }],
      forming: 2,
    });
    // A replay's bars stop before: so do the lanes and the marks.
    expect(laneView(LANES, [0])).toMatchObject({ lanes: ['0', '0', '-'], marks: [], forming: 1 });
  });

  it('names the bars it read and what the chart hides', () => {
    const read = { adjusted: true, extended: true };
    expect(barsRead(read, '5m', { adjusted: true, extended: true })).toEqual({
      reads: '5m bars, adjusted, extended hours',
      note: null,
    });
    expect(barsRead(read, '5m', { adjusted: false }).note).toBe(
      'the chart is not adjusted, the chart hides the extended hours',
    );
    // Extra bars on the chart are blank lanes, not a mismatch.
    expect(
      barsRead({ ...read, extended: false }, '5m', { adjusted: true, extended: true }).note,
    ).toBe(null);
  });

  it('opens a watcher on its symbol and interval; one of several keeps the chart’s symbol', () => {
    const watcher = {
      ...WATCHER,
      rule: undefined,
      body: { rule: { ...WATCHER.rule, interval: '1h' } },
    };
    const alert = watcher as unknown as Parameters<typeof openWatcherLanes>[0];
    useUiStore.getState().setView('board');
    openWatcherLanes(alert, null);
    expect(useChartStore.getState()).toMatchObject({ symbol: 'AAPL', interval: '1h' });
    expect(useLaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    expect(useUiStore.getState().view).toBe('chart');
    openRowLanes(alert, { alert_id: 'w1', symbol: 'TSLA' });
    expect(useChartStore.getState().symbol).toBe('TSLA');
  });

  it('reads a watcher the page does not know yet', async () => {
    stub();
    openRowLanes(undefined, { alert_id: 'w1', symbol: 'TSLA' });
    await waitFor(() => {
      expect(useLaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    });
    expect(useChartStore.getState().symbol).toBe('TSLA');
  });
});
