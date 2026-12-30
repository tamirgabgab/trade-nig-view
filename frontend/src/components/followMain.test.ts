import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { setFollowing, useFollowStore } from '../store/followStore.ts';
import { recordHistory, useHistoryStore } from '../store/historyStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useMainWindow } from '../store/windowLink.ts';
import { loadChart, setGrid, useWorkspaceStore } from '../store/workspaceStore.ts';
import { SETTLE_MS, startFollowing } from './followMain.ts';

/** What the main window says. */
const main = (symbol: string, interval: '1D' | '1W' = '1D') => {
  useMainWindow.setState({ main: { symbol, interval } });
};
const symbol = () => useChartStore.getState().symbol;
const settle = () => vi.advanceTimersByTimeAsync(SETTLE_MS);
const ready = vi.fn<(symbol: string) => Promise<void>>(() => Promise.resolve());
let gone: string;
let stop: () => void;

beforeEach(() => {
  vi.useFakeTimers();
  for (const store of [
    useChartStore,
    useWorkspaceStore,
    useUiStore,
    useReplayStore,
    useDrawingStore,
    useMainWindow,
    useHistoryStore,
  ] as { setState: (s: object, r: true) => void; getInitialState: () => object }[])
    store.setState(store.getInitialState(), true);
  useUiStore.setState({ view: 'chart' });
  useFollowStore.setState({ interval: false, crosshair: false, waiting: null, heard: null });
  setFollowing(true);
  useLayoutStore.setState({ name: 'Second window', status: 'saved', pending: {} });
  ready.mockClear();
  gone = '';
  stop = startFollowing(ready, (s) => s === gone);
});
afterEach(() => {
  stop();
  sessionStorage.clear();
  vi.useRealTimers();
});

test('only the last of symbols passed quickly is loaded, and it is no step to undo', async () => {
  const forget = recordHistory();
  main('MSFT');
  main('NVDA');
  main('SPY');
  await settle();
  expect(symbol()).toBe('SPY');
  expect(ready.mock.calls).toEqual([['SPY']]);
  expect(useHistoryStore.getState().past).toEqual([]);
  expect(useFollowStore.getState().on).toBe(true);
  forget();
});

test('a symbol picked here stops it over a reload; following again takes the main one’s', async () => {
  main('MSFT');
  await settle();
  useChartStore.getState().setSymbol('NVDA');
  expect(useFollowStore.getState().on).toBe(false);
  expect(sessionStorage.getItem('chartlab.follow.paused')).toBe('1');
  main('SPY');
  await settle();
  expect(symbol()).toBe('NVDA');
  setFollowing(true);
  await settle();
  expect(symbol()).toBe('SPY');
});

test('the interval comes when asked, and one picked here stays until the main one’s changes', async () => {
  main('MSFT', '1W');
  await settle();
  expect(useChartStore.getState().interval).toBe('1D');
  useFollowStore.setState({ interval: true });
  await settle();
  expect(useChartStore.getState().interval).toBe('1W');
  useChartStore.getState().setInterval('1h');
  main('NVDA', '1W');
  await settle();
  expect([symbol(), useChartStore.getState().interval]).toEqual(['NVDA', '1h']);
  main('NVDA', '1D');
  await settle();
  expect(useChartStore.getState().interval).toBe('1D');
});

test.each([
  [
    'a dialog',
    () => useUiStore.setState({ modal: 'alert' }),
    () => useUiStore.setState({ modal: null }),
  ],
  [
    'a drawing',
    () => useDrawingStore.setState({ tool: 'trend_line' }),
    () => useDrawingStore.setState({ tool: null }),
  ],
  [
    'a replay',
    () => {
      useReplayStore.setState({ mode: 'picking' });
    },
    () => {
      useReplayStore.setState({ mode: 'off' });
    },
  ],
])('%s here makes the next symbol wait for its end', async (_, begin, end) => {
  begin();
  main('MSFT');
  await settle();
  expect(symbol()).not.toBe('MSFT');
  expect(useFollowStore.getState().waiting).toBe('MSFT');
  end();
  await settle();
  expect(symbol()).toBe('MSFT');
  expect(useFollowStore.getState().waiting).toBeNull();
});

test('a layout opened here gives its look, on the symbol that is followed', async () => {
  main('MSFT');
  await settle();
  // As `applyLayout`: the stored chart, then the layout's name.
  loadChart({
    chart: { ...useChartStore.getState(), symbol: 'SPY', interval: '1W' },
    instances: [],
  });
  useLayoutStore.setState({ name: 'Weekly' });
  expect(useFollowStore.getState().on).toBe(true);
  await settle();
  expect([symbol(), useChartStore.getState().interval]).toEqual(['MSFT', '1W']);
});

test('nothing is taken before the stored look is read', async () => {
  useLayoutStore.setState({ status: 'loading' });
  main('MSFT');
  await settle();
  expect(symbol()).not.toBe('MSFT');
  useLayoutStore.setState({ status: 'saved' });
  await settle();
  expect(symbol()).toBe('MSFT');
});

test('of a grid the first chart follows, and the others keep their own symbol', async () => {
  setGrid('1x2');
  const { charts } = useWorkspaceStore.getState();
  useWorkspaceStore.setState({
    active: 1,
    charts: [{ chart: { ...useChartStore.getState() }, instances: [] }, ...charts.slice(1)],
  });
  useChartStore.getState().setSymbol('BTC-USD'); // the second one's
  expect(useFollowStore.getState().on).toBe(true);
  main('MSFT');
  await settle();
  expect(useWorkspaceStore.getState().charts[0]?.chart.symbol).toBe('MSFT');
  expect(symbol()).toBe('BTC-USD');
});

test('a symbol whose list came late is not put over the next one, and its interval is not lost', async () => {
  useFollowStore.setState({ interval: true });
  let late: () => void = () => undefined;
  ready.mockImplementationOnce(
    () =>
      new Promise(
        (done) =>
          (late = () => {
            done();
          }),
      ),
  );
  main('NEW', '1W');
  await settle();
  main('NVDA', '1W');
  await settle();
  expect(symbol()).toBe('NVDA');
  late();
  await settle();
  expect([symbol(), useChartStore.getState().interval]).toEqual(['NVDA', '1W']);
});

test('Undo here takes back what was done here, not the symbol that came', async () => {
  const forget = recordHistory();
  useChartStore.getState().setInterval('1W');
  useDrawingStore.getState().load('AAPL', 1, []);
  useDrawingStore.getState().add({ id: 'a' } as never);
  main('NVDA');
  await settle();
  useHistoryStore.getState().undo();
  expect([symbol(), useChartStore.getState().interval]).toEqual(['NVDA', '1D']);
  expect(useFollowStore.getState().on).toBe(true);
  forget();
});

test('a symbol that is in no list any more gives way to the main one’s, and it goes on following', async () => {
  main('MSFT');
  loadChart({ chart: { ...useChartStore.getState(), symbol: 'OLD' }, instances: [] });
  gone = 'OLD';
  useChartStore.getState().setSymbol('AAPL'); // as the start-up does by itself
  expect(useFollowStore.getState().on).toBe(true);
  await settle();
  expect(symbol()).toBe('MSFT');
});

test('the main window opened again on the same interval is no change of it', async () => {
  useFollowStore.setState({ interval: true });
  main('MSFT', '1W');
  await settle();
  useChartStore.getState().setInterval('1h');
  useMainWindow.setState({ main: null });
  main('MSFT', '1W');
  await settle();
  expect(useChartStore.getState().interval).toBe('1h');
});
