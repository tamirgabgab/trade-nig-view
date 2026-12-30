import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { listen, useMainWindow } from '../store/windowLink.ts';
import { followerStorage, roleOf, windowAddress } from '../store/windowRole.ts';
import { openOnChart } from './openOnChart.ts';
import { chartHere, showOnChart } from './showOnChart.ts';

const role = vi.hoisted(() => ({ now: 'main' }));
vi.mock('../store/windowRole.ts', async (original) => {
  const real = await original<typeof import('../store/windowRole.ts')>();
  return Object.defineProperty({ ...real }, 'windowRole', { get: () => role.now });
});

const sent: unknown[] = [];
let stop: () => void;
beforeEach(() => {
  role.now = 'page';
  sent.length = 0;
  useChartStore.setState(useChartStore.getInitialState());
  useUiStore.setState({ ...useUiStore.getInitialState(), view: 'portfolio' });
  useMainWindow.setState({ main: { symbol: 'AAPL', interval: '1D' } });
  vi.stubGlobal(
    'BroadcastChannel',
    class {
      postMessage(message: unknown) {
        sent.push(message);
      }
      close() {
        return undefined;
      }
    },
  );
  stop = listen(() => undefined);
});
afterEach(() => {
  stop();
  vi.unstubAllGlobals();
  useMainWindow.setState({ main: null });
});

const here = () => [useChartStore.getState().symbol, useUiStore.getState().view];

test('a page’s own window sends the symbol to the main window and stays', () => {
  showOnChart('NVDA', { interval: '1W', day: '2026-12-11' });
  expect(sent).toEqual([
    { kind: 'chart', symbol: 'NVDA', place: { interval: '1W', day: '2026-12-11' } },
  ]);
  expect(here()).toEqual(['AAPL', 'portfolio']);
  expect(useUiStore.getState().toast?.message).toBe('NVDA sent to the main window’s chart');
});

test('a market event goes to the main window’s own symbol, not to this one’s (DH9)', () => {
  useMainWindow.setState({ main: { symbol: 'NVDA', interval: '1D' } });
  openOnChart(null, '2026-12-11');
  expect(sent).toEqual([{ kind: 'chart', symbol: 'NVDA', place: { day: '2026-12-11' } }]);
  role.now = 'main';
  openOnChart(null, '2026-12-11');
  expect(here()).toEqual(['AAPL', 'chart']);
});

test.each([
  ['the main window', () => (role.now = 'main')],
  ['the window that follows', () => (role.now = 'follow')],
  [
    'a page’s window with no main one open',
    () => {
      useMainWindow.setState({ main: null });
    },
  ],
  ['a page’s window already on its chart', () => useUiStore.setState({ view: 'chart' })],
])('%s charts it itself', (_, set) => {
  set();
  showOnChart('NVDA', { interval: '1W' });
  expect(sent).toEqual([]);
  expect(here()).toEqual(['NVDA', 'chart']);
  expect(useChartStore.getState().interval).toBe('1W');
});

test('a side panel’s tab and the indicators go with the symbol, each added once', () => {
  const ema = { id: 'ema', params: { length: 20 } };
  showOnChart('NVDA', { tab: 'news', indicators: [ema] });
  expect(sent).toEqual([
    { kind: 'chart', symbol: 'NVDA', place: { tab: 'news', indicators: [ema] } },
  ]);
  useIndicatorStore.setState({ instances: [] });
  chartHere('NVDA', { tab: 'news', indicators: [ema] });
  chartHere('NVDA', { indicators: [ema] });
  expect(useIndicatorStore.getState().instances.map((i) => i.id)).toEqual(['ema']);
  expect(useUiStore.getState().sidebarTab).toBe('news');
});

test('a window’s part is in its address, and anything else is the main one', () => {
  expect(windowAddress('follow', '#/chart')).toBe('/?window=follow#/chart');
  expect(['?window=follow', '?window=page', '?window=x', ''].map(roleOf)).toEqual([
    'follow',
    'page',
    'main',
    'main',
  ]);
});

test('the window that follows starts from the main one’s look and then keeps its own', () => {
  localStorage.setItem('chartlab.zz', 'main');
  const own = followerStorage({ first: true });
  expect(own.getItem('chartlab.zz')).toBe('main');
  expect(followerStorage({ first: false }).getItem('chartlab.zz')).toBeNull();
  own.setItem('chartlab.zz', 'second');
  expect(own.getItem('chartlab.zz')).toBe('second');
  expect(localStorage.getItem('chartlab.zz')).toBe('main');
  own.removeItem('chartlab.zz');
  expect(own.getItem('chartlab.zz')).toBe('main');
  localStorage.clear();
});
