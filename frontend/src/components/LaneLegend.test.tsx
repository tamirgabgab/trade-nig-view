import type { QueryClient } from '@tanstack/react-query';
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Lanes } from '../api/lanes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useLaneLooks } from '../store/laneLooks.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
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
import { openWatcherLanes } from './openLanes.ts';
import { barsRead, busValue, laneView } from './useLogicLanes.ts';

vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'));

const WATCHER = {
  ...PRICE_ALERT,
  id: 'w1',
  title: 'Dip',
  rule: { kind: 'watcher', interval: '1D', filters: { groups: [] } },
};

const lane = (id: number, label: string, states: string, extra: object = {}) => ({
  id,
  under: [],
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

/** `LANES` with its last two lanes read as one value. */
const BUSED = {
  ...LANES,
  lanes: [
    lane(0, 'Rule', '011'),
    lane(-1, 'Bus of 2 lanes', '', {
      folds: true,
      bits: [
        { id: 1, label: 'any of', states: '011' },
        { id: 2, label: 'RSI 14 < 45', states: '-10' },
      ],
    }),
  ],
} satisfies Lanes;

interface Asked {
  toggled: number[];
  skip: number;
  symbol: string;
  start: number;
  end: number;
  buses: Record<string, number[]>;
}
const asked: Asked[] = [];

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
      const body = JSON.parse(init?.body as string) as (typeof asked)[number];
      asked.push(body);
      return body.symbol === 'TSLA' ? new Promise(() => undefined) : jsonResponse(lanes); // loads
    },
  });
}

let client: QueryClient;

/** The chart with the watcher's lanes open and its pane laid out. */
async function analyzer() {
  useLaneStore.getState().open({ kind: 'watcher', alertId: 'w1' });
  ({ client } = renderWithQuery(<ChartArea />));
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
  useLaneLooks.setState({ looks: {} });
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
    expect(region).toHaveTextContent('+ 3 more lanes');
    expect(asked[0]).toMatchObject({ symbol: 'AAPL', toggled: [] });
    expect(liveEngine().lanes).toEqual({
      lanes: ['011', '011', '-10'].map((s) => ({ cells: s.split(''), bus: false, color: null })),
      style: 'wave',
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
    await user.click(await within(region).findByRole('button', { name: /^1 ?any of/ }));
    await waitFor(() => {
      expect(asked.at(-1)?.toggled).toEqual([1]);
    });
    expect(rows(region)).toHaveLength(3); // the old lanes until the new are in
    await user.click(within(region).getByRole('button', { name: 'Close the Logic analyzer' }));
    expect(screen.queryByRole('region', { name: 'Logic analyzer' })).not.toBeInTheDocument();
    expect(liveEngine().lanes).toBeNull();
    expect(liveEngine().lines).toEqual([]);
  });

  it('names a lane and colours it, a group’s colour over its own conditions (LK9b)', async () => {
    const inside = lane(2, 'RSI 14 < 45', '-10', { under: [1], depth: 2 });
    stub({ ...LANES, lanes: [...LANES.lanes.slice(0, 2), inside] });
    const user = userEvent.setup();
    const region = await analyzer();
    await user.click(await within(region).findByRole('button', { name: 'Edit lane: any of' }));
    const editor = screen.getByRole('dialog', { name: 'Edit lane: any of' });
    await user.keyboard('Low'); // the name is what is typed
    expect(rows(region)[1]).toBe('1Low');
    expect(within(region).getByText('Low')).toHaveAttribute('title', 'any of'); // its own words
    fireEvent.change(within(editor).getByLabelText('Color'), { target: { value: '#ff00ff' } });
    const colors = () => liveEngine().lanes?.lanes.map((l) => l.color);
    expect(colors()).toEqual([null, '#ff00ff', '#ff00ff']);
    expect(useLaneLooks.getState().looks).toEqual({
      'watcher:w1': { names: { '1': 'Low' }, colors: { '1': '#ff00ff' }, buses: {} },
    });

    // A colour from its group is not its own to reset.
    await user.click(within(region).getByRole('button', { name: 'Edit lane: RSI 14 < 45' }));
    expect(screen.getByLabelText('Color')).toHaveValue('#ff00ff');
    expect(screen.queryByRole('button', { name: 'Reset color' })).not.toBeInTheDocument();

    await user.click(within(region).getByRole('button', { name: 'Edit lane: Low' }));
    await user.click(screen.getByRole('button', { name: 'Reset color' }));
    await user.clear(screen.getByLabelText('Name'));
    expect(rows(region)[1]).toBe('1any of');
    expect(colors()).toEqual([null, null, null]);
    expect(useLaneLooks.getState().looks).toEqual({}); // nothing of its own is nothing kept
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(within(region).getByRole('button', { name: 'Edit lane: any of' })).toHaveFocus();
  });

  it('combines lanes into a bus, shows its value in each format and splits it (LK9b)', async () => {
    stub();
    const user = userEvent.setup();
    const region = await analyzer();
    await user.click(await within(region).findByRole('button', { name: 'Edit lane: any of' }));
    // The rule's own lane is not one to combine with.
    expect(screen.getAllByRole('checkbox', { name: /any of|RSI|Rule/ })).toHaveLength(1);
    stub(BUSED);
    await user.click(screen.getByRole('checkbox', { name: 'RSI 14 < 45' }));
    // The editor goes on with the bus.
    const editor = await screen.findByRole('dialog', { name: 'Edit lane: Bus of 2 lanes' });
    expect(asked.at(-1)?.buses).toEqual({ '1': [1, 2] });
    expect(rows(region)).toEqual(['1Rule', '10Bus of 2 lanes']);
    expect(liveEngine().lanes?.lanes[1]).toEqual({
      cells: ['0x', '11', '10'],
      bus: true,
      color: null,
    });
    expect(within(region).getByText('Bus of 2 lanes')).toHaveAttribute(
      'title',
      'any of = True\nRSI 14 < 45 = False',
    );
    await user.selectOptions(within(editor).getByLabelText('Value as'), 'count');
    expect(rows(region)[1]).toBe('1/2Bus of 2 lanes');
    const sent = asked.length;
    await user.type(within(editor).getByLabelText('Name'), 'Entry');
    expect(rows(region)[1]).toBe('1/2Entry');
    expect(asked).toHaveLength(sent); // the look is the page's: nothing is read again

    await user.click(within(region).getByRole('button', { name: /^1\/2/ })); // opened
    await waitFor(() => {
      expect(asked.at(-1)?.toggled).toEqual([-1]);
    });
    await user.click(within(region).getByRole('button', { name: 'Edit lane: Entry' }));

    // Split: until the server answers its row is there with its own words, and nothing to edit.
    stubApi({
      '/api/lanes': (_url, init) => {
        asked.push(JSON.parse(init?.body as string) as Asked);
        return new Promise(() => undefined);
      },
    });
    await user.click(screen.getByRole('button', { name: 'Split the bus' }));
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({ buses: {}, toggled: [] }); // the next bus 1 is folded
    });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(rows(region)[1]).toBe('10Bus of 2 lanes');
    expect(within(region).getByRole('button', { name: /^Edit lane: Bus/ })).toBeDisabled();
    expect(useLaneLooks.getState().looks).toEqual({});
  });

  it('its editor keeps the chart’s keys to itself, and closes with the symbol’s lanes (LK9b)', async () => {
    stub();
    const user = userEvent.setup();
    const onKey = vi.fn();
    window.addEventListener('keydown', onKey);
    const region = await analyzer();
    await user.click(await within(region).findByRole('button', { name: 'Edit lane: any of' }));
    const editor = screen.getByRole('dialog', { name: 'Edit lane: any of' });
    await user.click(within(editor).getByText('any of')); // off the fields
    expect(document.body).not.toHaveFocus();
    await user.keyboard('d{Delete}');
    expect(onKey).not.toHaveBeenCalled();
    await user.keyboard('{Control>}s{/Control}'); // the app's own, as in any field
    expect(onKey).toHaveBeenCalled();
    window.removeEventListener('keydown', onKey);

    act(() => {
      useChartStore.getState().setSymbol('TSLA');
    });
    await waitFor(() => {
      expect(region).toHaveTextContent('Loading…');
    });
    act(() => {
      useChartStore.getState().setSymbol('AAPL');
    });
    await waitFor(() => {
      expect(rows(region)).toHaveLength(3);
    });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('writes a bus’s value as bits, hex digits or a count, x where it is undecided (LK9b)', () => {
    const all = (states: string) =>
      (['bits', 'hex', 'count'] as const).map((format) => busValue(states, format));
    expect(all('101')).toEqual(['101', '5', '2/3']);
    expect(all('11010')).toEqual(['11010', '1A', '3/5']);
    expect(all('1-010')).toEqual(['1x010', '1x', 'x/5']); // the first digit is decided
    expect(all('0000')).toEqual(['0000', '0', '0/4']);
  });

  it('draws filled blocks when Settings › Chart says so (LK9b)', async () => {
    stub();
    const { chart, set } = useSettingsStore.getState();
    set({ chart: { ...chart, laneStyle: 'filled' } });
    await analyzer();
    await waitFor(() => {
      expect(liveEngine().lanes?.style).toBe('filled');
    });
    set({ chart });
  });

  it('shows a machine’s state after each bar’s close, and the last close’s while one forms (LK15)', async () => {
    const states = {
      ...lane(0, 'State', '-1'),
      machine: { names: ['Idle', 'Breakout'], again: [1] },
    };
    // The chart's third bar is still forming: the machine has none there.
    const marks = [{ at: 1, kind: 'fired' as const, text: 'Fired on entering Breakout' }];
    const times = LANES.time.slice(0, 2);
    stub({ ...LANES, time: times, closed: 2, lanes: [states], more: 0, marks });
    const region = await analyzer();
    await waitFor(() => {
      expect(rows(region)).toEqual(['BreakoutState']);
    });
    expect(region).not.toHaveTextContent('▲ Fired on entering Breakout'); // on the bar before it
    expect(region).toHaveTextContent('▲ in the log · △ would have fired');
    expect(region).not.toHaveTextContent('did not fire');
    expect(liveEngine().lanes?.lanes).toEqual([
      {
        cells: ['-', '1', ' '],
        bus: true,
        states: { names: ['Idle', 'Breakout'], again: new Set([1]) },
        color: null,
      },
    ]);
    act(() => {
      liveEngine().hover(0);
    });
    expect(rows(region)).toEqual(['xState']);
    act(() => {
      liveEngine().hover(1);
    });
    expect(region).toHaveTextContent('▲ Fired on entering Breakout');
    expect(within(region).getByText('Breakout')).toHaveAttribute(
      'title',
      'Its state after the bar’s close',
    );
  });

  it('shows the lanes past the twelve in turns, the rule’s first', async () => {
    stub();
    const user = userEvent.setup();
    const region = await analyzer();
    await user.click(await within(region).findByRole('button', { name: '+ 3 more lanes' }));
    await waitFor(() => {
      expect(asked.at(-1)?.skip).toBe(2); // past the two shown after the rule's
    });
    stub({ ...LANES, more: 0 }); // the last ones
    act(() => {
      useLaneStore.getState().setSkip(4);
    });
    await user.click(
      await within(region).findByRole('button', { name: 'Back to the first lanes' }),
    );
    expect(useLaneStore.getState().skip).toBe(0);
  });

  it('keeps the lanes when a refresh fails', async () => {
    stub();
    const region = await analyzer();
    await waitFor(() => {
      expect(rows(region)).toHaveLength(3);
    });
    stubApi({ '/api/lanes': { status: 500, body: { detail: 'down' } } });
    await act(() => client.refetchQueries({ queryKey: ['lanes'] }));
    const [query] = client.getQueryCache().findAll({ queryKey: ['lanes'], type: 'active' });
    expect(query?.state.status).toBe('error');
    expect(rows(region)).toHaveLength(3);
  });

  it('keeps the pane’s height while another symbol’s lanes load', async () => {
    stub();
    const region = await analyzer();
    await waitFor(() => {
      expect(liveEngine().lanes?.rows).toBe(5);
    });
    act(() => {
      useChartStore.getState().setSymbol('TSLA');
    });
    await waitFor(() => {
      expect(region).toHaveTextContent('Loading…');
    });
    expect(liveEngine().lanes).toMatchObject({ lanes: [], rows: 5 });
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

  it('says that a watcher is not there any more', async () => {
    stub(LANES, []);
    const region = await analyzer();
    expect(region).toHaveTextContent('This watcher is not in your alerts.');
    expect(asked).toEqual([]);
  });

  it('lines the lanes up with the bars by time: a bar the rule does not have stays blank', () => {
    // The chart's bars: one the rule lacks, then its second and third.
    expect(laneView(LANES, [undefined, 1, 2])).toMatchObject({
      lanes: [' 11', ' 11', ' 10'].map((s) => ({ cells: s.split('') })),
      marks: [{ at: 1, kind: 'swallowed' }],
      forming: 2,
    });
    // A replay's bars stop before: so do the lanes and the marks.
    expect(laneView(LANES, [0])).toMatchObject({
      lanes: ['0', '0', '-'].map((s) => ({ cells: [s] })),
      marks: [],
      forming: 1,
    });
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
    useUiStore.getState().setView('board');
    openWatcherLanes('w1', '1h', null);
    expect(useChartStore.getState()).toMatchObject({ symbol: 'AAPL', interval: '1h' });
    expect(useLaneStore.getState().target).toEqual({ kind: 'watcher', alertId: 'w1' });
    expect(useUiStore.getState().view).toBe('chart');
    openWatcherLanes('w1', '1h', 'TSLA');
    expect(useChartStore.getState().symbol).toBe('TSLA');
    // A replay locks the interval: it stays on the same one, and ends for another.
    useReplayStore.setState({ mode: 'on', symbol: 'TSLA' });
    openWatcherLanes('w1', '1h', 'TSLA');
    expect(useReplayStore.getState().mode).toBe('on');
    openWatcherLanes('w1', '1D', 'TSLA');
    expect(useReplayStore.getState().mode).toBe('off');
    expect(useChartStore.getState().interval).toBe('1D');
  });
});
