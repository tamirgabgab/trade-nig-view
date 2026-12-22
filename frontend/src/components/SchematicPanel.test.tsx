import { act, fireEvent, renderHook, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Bar } from '../api/bars.ts';
import type { SeriesQuery } from '../api/indicators.ts';
import type { SchematicBody } from '../api/schematic.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSchematicStore } from '../store/schematicStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { blockOf, schematicOf, TEXT } from '../test/schematicBody.ts';
import { SchematicPanel } from './SchematicPanel.tsx';
import { useFolds } from './useFolds.ts';

const HOUR = 3600;
const SERIES: SeriesQuery = {
  symbol: 'AAPL',
  interval: '1h',
  adjusted: true,
  transform: 'none',
  extended: false,
};
/** `n` hourly bars that end at `last`. */
const bars = (n: number, last = 1000 * HOUR) =>
  Array.from({ length: n }, (_, i) => ({ time: last - (n - 1 - i) * HOUR })) as Bar[];

const watcher = (id: string, title: string, rule: object = {}) => ({
  ...PRICE_ALERT,
  id,
  title,
  rule: { kind: 'watcher', interval: '1D', filters: { groups: [] }, ...rule },
});

const expression = (more: object = {}) => ({
  uid: 'e1',
  id: 'expr',
  visible: true,
  params: { expression: TEXT, calendar: 'auto', zone: 'auto' },
  styles: {},
  ...more,
});

const asked: SchematicBody[] = [];

/** The rule's bars between the two asked for: more than the chart's (its half hours too). */
function between(body: SchematicBody): (string | number)[] {
  if (body.to == null) return [];
  if (body.start == null) return ['2026-12-17', '2026-12-18'];
  const time: number[] = [];
  for (let t = body.start; t <= body.to.time; t += HOUR / 2) time.push(t);
  return time;
}

function setUp({ alerts = [], instances = [expression()] as object[], n = 3 } = {}) {
  asked.length = 0;
  stubApi({
    '/api/alerts': { body: alertsBody(1, [], alerts) },
    '/api/schematic': (_url, init) => {
      const body = JSON.parse(init?.body as string) as SchematicBody;
      asked.push(body);
      return jsonResponse(schematicOf(body, between(body)));
    },
  });
  useIndicatorStore.setState({ instances: instances as never });
  useChartDataStore.setState({
    data: { bars: bars(n), decimals: 2, hasVolume: false, views: [], gaps: [], series: SERIES },
  });
  return userEvent.setup();
}

beforeEach(() => {
  useSchematicStore.setState(useSchematicStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
});

afterEach(() => {
  useIndicatorStore.setState({ instances: [], seq: 0 });
  vi.unstubAllGlobals();
});

const drawing = () => screen.findByRole('group', { name: 'Schematic on AAPL' });
const block = (name: string | RegExp) => screen.getByRole('button', { name });

describe('SchematicPanel (LK12)', () => {
  it('draws an expression with its values on the last bar, and says each in words', async () => {
    setUp();
    renderWithQuery(<SchematicPanel />);
    expect(within(await drawing()).getAllByRole('button')).toHaveLength(8);
    expect(asked[0]).toMatchObject({
      symbol: 'AAPL',
      of: { kind: 'expression', text: TEXT, interval: '1h' },
      to: { time: 1000 * HOUR, interval: '1h' },
      start: 998 * HOUR,
    });
    expect(asked[0]).not.toHaveProperty('replay');
    expect(block('rsi(14): 48.00')).toBeInTheDocument();
    expect(block('rsi(14) < 30: not true')).toBeInTheDocument();
    expect(block('latch(rsi(14) < 30, rsi(14) > 60): undecided')).toBeInTheDocument();
    expect(screen.getByText(/· not true$/)).toBeInTheDocument();
  });

  it('follows the crosshair by the bar’s time, as the rule may have more bars', async () => {
    setUp();
    renderWithQuery(<SchematicPanel />);
    await drawing();
    act(() => {
      useChartDataStore.setState({ hoverIndex: 1 });
    });
    // Three of the chart's bars are five of the rule's: the chart's second is the rule's third.
    expect(block('rsi(14): 46.00')).toBeInTheDocument();
    expect(block('close > sma(20): true')).toBeInTheDocument();
    expect(asked).toHaveLength(1);
  });

  it('asks for older bars when the crosshair goes past those it has', async () => {
    setUp({ n: 600 });
    renderWithQuery(<SchematicPanel />);
    await drawing();
    act(() => {
      useChartDataStore.setState({ hoverIndex: 0 });
    });
    expect(screen.getByText('Reading this bar…')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByText('Reading this bar…')).toBeNull();
    });
    expect(asked.map((b) => [b.start, b.to?.time])).toEqual([
      [489 * HOUR, 1000 * HOUR],
      [401 * HOUR, 488 * HOUR],
    ]);
  });

  it('marks a block’s part of the text, and the block of a part; the arrows go on', async () => {
    const user = setUp();
    renderWithQuery(<SchematicPanel />);
    await drawing();
    await user.click(block(/^rsi\(14\): /));
    const text = screen.getByRole('list', { name: 'The rule’s text' });
    const marked = () => [...text.querySelectorAll('mark')].map((m) => m.textContent);
    expect(marked()).toEqual(['rsi(14)', 'rsi(14)']); // one block, read twice
    await user.click(within(text).getByText('sma(20)'));
    expect(block(/^sma\(20\): /)).toHaveAttribute('aria-pressed', 'true');
    expect(marked()).toEqual(['sma(20)']);
    act(() => {
      block(/^sma\(20\): /).focus();
    });
    await user.keyboard('{ArrowRight}');
    expect(block(/^close > sma\(20\): /)).toHaveFocus();
    // With Shift the arrow is the replay's.
    await user.keyboard('{Shift>}{ArrowRight}{/Shift}');
    expect(block(/^close > sma\(20\): /)).toHaveFocus();
    await user.keyboard('{ArrowRight}{ArrowLeft}{ArrowLeft}');
    expect(block(/^rsi\(14\) < 30: /)).toHaveFocus();
  });

  it('folds a block into one box and opens it again', async () => {
    const user = setUp();
    renderWithQuery(<SchematicPanel />);
    await drawing();
    await user.click(block(/60\): undecided$/));
    await user.click(block(/^Fold latch/));
    expect(screen.queryByRole('button', { name: /^rsi\(14\): / })).toBeNull();
    await user.click(block(/^Open the 3 parts of latch/));
    expect(block(/^rsi\(14\): /)).toBeInTheDocument();
  });

  it('folds one of two gates that are written alike', () => {
    const blocks = [
      blockOf([], 'a', 'a'),
      blockOf([], 'or', 'or', [0, '1']),
      blockOf([], 'or', 'or', [0, '2']),
      blockOf([], 'and', 'and', [1, 2]),
    ];
    const { result } = renderHook(() => useFolds(blocks, 3));
    act(() => {
      result.current.toggle(1);
    });
    expect([0, 1, 2, 3].map(result.current.folded)).toEqual([false, true, false, false]);
  });

  it('drags only while the button is down', async () => {
    setUp();
    renderWithQuery(<SchematicPanel />);
    const page = (await drawing()).parentElement as HTMLElement;
    page.setPointerCapture = () => undefined;
    page.hasPointerCapture = () => false;
    fireEvent.pointerDown(page, { button: 0, buttons: 1, clientX: 100, clientY: 100 });
    fireEvent.pointerMove(page, { buttons: 1, clientX: 60, clientY: 100 });
    expect(page.scrollLeft).toBe(40);
    // Let go outside: the page was not told.
    fireEvent.pointerMove(page, { buttons: 0, clientX: 20, clientY: 100 });
    fireEvent.pointerMove(page, { buttons: 1, clientX: 0, clientY: 100 });
    expect(page.scrollLeft).toBe(40);
  });

  it('shows a rule on another interval at its last closed bar, and offers its bars', async () => {
    const user = setUp({
      alerts: [watcher('w1', 'Dip'), watcher('w2', 'File', { strategy: 'x' })] as never,
    });
    useChartStore.setState({ interval: '1h' });
    renderWithQuery(<SchematicPanel />);
    await drawing();
    const rule = screen.getByRole('combobox', { name: 'Rule' });
    // A Python strategy has no rows.
    expect(within(rule).getAllByRole('option')).toHaveLength(2);
    await user.selectOptions(rule, 'Dip');
    await user.click(await screen.findByRole('button', { name: 'Show 1D bars' }));
    expect(asked.at(-1)).toEqual({
      symbol: 'AAPL',
      of: { kind: 'watcher', alert_id: 'w1' },
      to: { time: 1000 * HOUR, interval: '1h' },
    });
    expect(useChartStore.getState().interval).toBe('1D');
  });

  it('waits in a replay for the bar in flight, then asks for the newest', async () => {
    setUp();
    const waiting: (() => void)[] = [];
    stubApi({
      '/api/alerts': { body: alertsBody(1, [], []) },
      '/api/schematic': (_url, init) => {
        const body = JSON.parse(init?.body as string) as SchematicBody;
        asked.push(body);
        return new Promise((done) => {
          waiting.push(() => {
            done(jsonResponse(schematicOf(body, between(body))));
          });
        });
      },
    });
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: 1000 * HOUR });
    renderWithQuery(<SchematicPanel />);
    await waitFor(() => {
      expect(asked).toHaveLength(1);
    });
    const data = useChartDataStore.getState().data;
    if (data === null) throw new Error('no chart');
    for (const last of [1001, 1002, 1003])
      act(() => {
        useChartDataStore.setState({ data: { ...data, bars: bars(3, last * HOUR) } });
      });
    expect(asked).toHaveLength(1);
    waiting[0]?.();
    await waitFor(() => {
      expect(asked.map((b) => b.to?.time)).toEqual([1000 * HOUR, 1003 * HOUR]);
    });
    expect(asked[1]?.replay).toEqual({ time: 1003 * HOUR, interval: '1h' });
    // Another symbol's replay is not this chart's.
    act(() => {
      useReplayStore.setState({ symbol: 'MSFT' });
    });
    waiting[1]?.();
    await waitFor(() => {
      expect(asked).toHaveLength(3);
    });
    expect(asked[2]).not.toHaveProperty('replay');
  });

  it('says when there is no rule, or the one picked is gone', async () => {
    setUp({ instances: [] });
    const { unmount } = renderWithQuery(<SchematicPanel />);
    expect(await screen.findByText(/^No rule to draw yet/)).toBeInTheDocument();
    unmount();
    useSchematicStore.getState().show({ kind: 'watcher', alertId: 'gone' });
    renderWithQuery(<SchematicPanel />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'This watcher is not in your alerts.',
    );
  });
});
