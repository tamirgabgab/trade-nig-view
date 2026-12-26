import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { parseAlerts } from '../api/alerts.ts';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import userEvent from '@testing-library/user-event';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { useNewsStore } from '../store/newsStore.ts';
import { NEWS_DEFAULTS } from './newsView.ts';
import { useCursorStore } from '../store/cursorStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useStructureStore } from '../store/structureStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  activateChart,
  GRID_CHARTS,
  setGrid,
  updateChart,
  useWorkspaceStore,
} from '../store/workspaceStore.ts';
import { engines, liveEngine } from '../test/fakeChartEngine.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { NEWS_BODY } from '../test/newsBody.ts';
import {
  AAPL_BARS,
  barsBody,
  jsonResponse,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { formatDay } from './calendar.ts';
import { ChartArea, LOAD_OLDER_THRESHOLD } from './ChartArea.tsx';
import { setPointerChart } from './chartSync.ts';
import { IntervalSwitcher } from './IntervalSwitcher.tsx';
import { Watchlist } from './Watchlist.tsx';

vi.mock('../chart/ChartEngine.ts', () => import('../test/fakeChartEngine.ts'));

const requested: string[] = [];

function stubBars(): void {
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/bars': (url) => {
      const symbol = url.searchParams.get('symbol') ?? '';
      const interval = url.searchParams.get('interval') ?? '';
      requested.push(`${symbol} ${interval}`);
      return jsonResponse(barsBody(symbol, interval, AAPL_BARS));
    },
  });
}

function legend(): HTMLElement {
  return screen.getByLabelText('Price legend');
}

function field(name: string): string | null {
  return legend().querySelector(`[data-field="${name}"]`)?.textContent ?? null;
}

beforeEach(() => {
  engines.length = 0;
  requested.length = 0;
  localStorage.clear();
  useChartStore.setState(useChartStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
  useSettingsStore.setState({ heatmap: 'off' }); // rows are found by their symbol's text
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('ChartArea', () => {
  it('says what the symbol is under the legend (E0)', async () => {
    stubBars();
    renderWithQuery(<ChartArea />);
    expect(await within(legend()).findByTestId('symbol-about')).toHaveTextContent(
      'Technology Hardware · Information Technology: iPhone, Mac and services',
    );
  });

  it('passes where the provisional bars start and says so under the legend', async () => {
    const start = 1_770_301_800; // 2026-02-05 14:30 UTC: 16:30 in Israel
    const minutes = AAPL_BARS.map((bar, i) => ({ ...bar, time: start + 60 * i }));
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': () =>
        jsonResponse({
          ...barsBody('AAPL', '1m', minutes),
          source: 'alpaca',
          provisional_from: start + 60,
        }),
    });
    useChartStore.setState({ interval: '1m' });
    renderWithQuery(<ChartArea />);

    expect(
      await within(legend()).findByText(/From 16:31: provisional \(Yahoo\)/),
    ).toBeInTheDocument();
    expect(within(legend()).getByText(/Alpaca SIP, older bars load/)).toBeInTheDocument();
    expect(liveEngine().calls.at(-1)?.options).toMatchObject({ provisionalFrom: start + 60 });
  });

  it('draws the selected symbol and shows the last bar in the legend', async () => {
    stubBars();
    renderWithQuery(<ChartArea />);

    expect(await within(legend()).findByText('Apple Inc. · 1D · NASDAQ')).toBeInTheDocument();
    expect(field('C')).toBe('342.56');
    expect(field('O')).toBe('348.00');
    expect(field('change')).toBe('−6.65 (−1.90%)');
    expect(field('Vol')).toBe('62.35M');
    expect(legend().querySelector('[data-field="C"]')).toHaveClass('down');

    const call = liveEngine().calls.at(-1);
    expect(call?.bars).toHaveLength(3);
    expect(call?.options).toEqual({
      decimals: 2,
      tick: 2,
      hasVolume: true,
      provisionalFrom: null,
      regularHours: null,
      resetView: true,
      timeZone: 'Asia/Jerusalem',
    });
  });

  it('follows the crosshair and returns to the last bar when it leaves', async () => {
    stubBars();
    renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(field('C')).toBe('342.56');
    });

    act(() => {
      liveEngine().hover(1);
    });
    expect(field('C')).toBe('349.21');
    expect(field('change')).toBe('+5.11 (+1.49%)');
    expect(legend().querySelector('[data-field="C"]')).toHaveClass('up');

    act(() => {
      liveEngine().hover(0);
    });
    expect(field('change')).toBeNull(); // first bar: no previous close

    act(() => {
      liveEngine().hover(null);
    });
    expect(field('C')).toBe('342.56');
  });

  it('switches symbol from the watchlist and interval from the toolbar', async () => {
    const user = userEvent.setup();
    stubBars();
    renderWithQuery(
      <>
        <IntervalSwitcher />
        <ChartArea />
        <Watchlist />
      </>,
    );
    await waitFor(() => {
      expect(requested).toContain('AAPL 1D');
    });

    await user.click(await screen.findByText('TSLA'));
    expect(await within(legend()).findByText('Tesla, Inc. · 1D · NASDAQ')).toBeInTheDocument();
    expect(screen.getByText('TSLA').closest('tr')).toHaveAttribute('aria-current', 'true');

    await user.click(screen.getByRole('button', { name: '1 week' }));
    expect(await within(legend()).findByText('Tesla, Inc. · 1W · NASDAQ')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '1 week' })).toHaveAttribute('aria-pressed', 'true');

    expect(requested).toEqual(['AAPL 1D', 'TSLA 1D', 'TSLA 1W']);
    // One view reset per data set that arrived (the empty placeholder before AAPL does not count).
    const resets = liveEngine().calls.filter((c) => c.options.resetView && c.bars.length > 0);
    expect(resets).toHaveLength(3);
    expect(useChartStore.getState()).toMatchObject({ symbol: 'TSLA', interval: '1W' });
  });

  it('selects a watchlist row with the keyboard', async () => {
    const user = userEvent.setup();
    stubBars();
    renderWithQuery(<Watchlist />);

    const row = (await screen.findByText('SPX')).closest('tr');
    row?.focus();
    await user.keyboard('{Enter}');

    expect(useChartStore.getState().symbol).toBe('^GSPC');
  });

  it('shows 1h bars after switching to the 1 hour interval', async () => {
    const user = userEvent.setup();
    const hourly = AAPL_BARS.map((bar, i) => ({ ...bar, time: 1_770_301_800 + i * 3600 }));
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/bars': (url) => {
        const interval = url.searchParams.get('interval') ?? '';
        requested.push(`AAPL ${interval}`);
        return jsonResponse(barsBody('AAPL', interval, interval === '1h' ? hourly : AAPL_BARS));
      },
    });
    renderWithQuery(
      <>
        <IntervalSwitcher />
        <ChartArea />
      </>,
    );
    await within(legend()).findByText('Apple Inc. · 1D · NASDAQ');

    await user.click(screen.getByRole('button', { name: '1 hour' }));
    expect(await within(legend()).findByText('Apple Inc. · 1h · NASDAQ')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '1 hour' })).toHaveAttribute('aria-pressed', 'true');
    expect(
      liveEngine()
        .calls.at(-1)
        ?.bars.map((bar) => bar.time),
    ).toEqual(hourly.map((bar) => bar.time));
    expect(field('C')).toBe('342.56');
    expect(requested).toEqual(['AAPL 1D', 'AAPL 1h']);
  });

  it('falls back to the default symbol when the remembered one left the universe', async () => {
    useChartStore.setState({ symbol: 'GOLD' });
    stubBars();
    renderWithQuery(<ChartArea />);

    await waitFor(() => {
      expect(useChartStore.getState().symbol).toBe('AAPL');
    });
    expect(await within(legend()).findByText('Apple Inc. · 1D · NASDAQ')).toBeInTheDocument();
  });

  it('hides volume and uses the symbol decimals for forex', async () => {
    useChartStore.setState({ symbol: 'GBPUSD=X' });
    stubBars();
    renderWithQuery(<ChartArea />);

    await within(legend()).findByText('British Pound / US Dollar · 1D · FX');
    expect(field('Vol')).toBeNull();
    expect(field('C')).toBe('342.56000');
    expect(liveEngine().calls.at(-1)?.options).toMatchObject({ decimals: 5, hasVolume: false });
  });

  it('gives the engine the volume profiles of the Structure menu, sessions intraday only', async () => {
    useStructureStore.setState({ profileVisible: true, profileSessions: true });
    stubBars();
    renderWithQuery(<ChartArea />);
    await within(legend()).findByText(/Apple/);
    expect(liveEngine().profiles).toEqual({
      visible: true,
      sessions: null,
      fixed: [],
      rows: 24,
      valueArea: 0.7,
      width: 0.25,
    });
    // Settings › Chart's rows, value area and width (DEF12).
    const s = useSettingsStore.getState();
    act(() => {
      s.set({ chart: { ...s.chart, profile: { rows: 40, valueAreaPct: 80, widthPct: 30 } } });
    });
    expect(liveEngine().profiles).toMatchObject({ rows: 40, valueArea: 0.8, width: 0.3 });
    useSettingsStore.setState(useSettingsStore.getInitialState());
    useStructureStore.setState(useStructureStore.getInitialState());
  });

  it('shows the error and retries', async () => {
    const user = userEvent.setup();
    let fail = true;
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/bars': () =>
        fail
          ? jsonResponse({ title: 'Data unavailable', detail: 'No data for AAPL', code: 'x' }, 503)
          : jsonResponse(barsBody('AAPL', '1D', AAPL_BARS)),
    });
    renderWithQuery(<ChartArea />);

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Could not load AAPL (1D)');
    expect(alert).toHaveTextContent('No data for AAPL');

    fail = false;
    await user.click(within(alert).getByRole('button', { name: 'Try again' }));
    await waitFor(() => {
      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    });
    expect(field('C')).toBe('342.56');
  });

  it('disposes the chart engine on unmount', async () => {
    stubBars();
    const { unmount } = renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(field('C')).toBe('342.56');
    });
    const engine = liveEngine();

    unmount();
    expect(engine.disposed).toBe(true);
  });

  it('marks the Strategy tab signals on their bars, only on a decision interval', async () => {
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': (url) =>
        jsonResponse(barsBody('AAPL', url.searchParams.get('interval') ?? '', AAPL_BARS)),
      '/api/strategy-profiles': {
        body: [
          {
            id: 'position',
            label: 'Position',
            description: '',
            decision_intervals: ['1D'],
            context_intervals: ['1W'],
            cap_period: 'month',
            default_max_trades: 10,
            overnight: true,
          },
        ],
      },
      '/api/strategies/signals': {
        body: {
          symbol: 'AAPL',
          interval: '1D',
          bars: 3,
          long_entry: ['2026-11-19', '2001-01-02'], // the second is not a loaded bar
          long_exit: [],
          short_entry: [],
          short_exit: [],
          conflict: ['2026-11-20'],
        },
      },
    });
    useStrategyStore.setState({
      profile: 'position',
      show: true,
      current: {
        source: 'example',
        name: 'x',
        revision: 0,
        strategy: { kind: 'python', profile: 'position', module: 'm', description: '' },
      },
    });
    renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(liveEngine().signals).toEqual([
        { index: 1, kind: 'long_entry' },
        { index: 2, kind: 'conflict' },
      ]);
    });
    act(() => {
      useChartStore.getState().setInterval('1W');
    });
    await waitFor(() => {
      expect(liveEngine().signals).toEqual([]);
    });
    useStrategyStore.setState(useStrategyStore.getInitialState());
  });

  it('draws the last backtest’s trades on their bars, only on its symbol and bars', async () => {
    const stats = { trades: 1, net_profit: 0, win_rate: null, profit_factor: null };
    const trade = (entry: string, exit: string) => ({
      side: 'long',
      entry_time: entry,
      entry_price: 10,
      exit_time: exit,
      exit_price: 11,
      reason: 'exit',
      bars: 1,
      pnl: 100,
      ret: 0.1,
      r_multiple: null,
      mae: 0,
      mfe: 0.1,
    });
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': (url) =>
        jsonResponse(barsBody('AAPL', url.searchParams.get('interval') ?? '', AAPL_BARS)),
      '/api/backtest': {
        body: {
          symbol: 'AAPL',
          interval: '1D',
          strategy: {},
          buy_and_hold: {},
          hindsight: {},
          decisions: {},
          sides: { all: stats, long: stats, short: stats },
          // The second trade's entry is not a loaded bar.
          trades: [trade('2026-11-19', '2026-11-20'), trade('2001-01-02', '2026-11-20')],
        },
      },
    });
    const strategy = { kind: 'python', profile: 'position', module: 'm', description: '' } as const;
    useStrategyStore.setState({
      showTrades: true,
      current: { source: 'example', name: 'x', revision: 0, strategy },
      run: {
        query: {
          symbol: 'AAPL',
          interval: '1D',
          strategy,
          settings: { ...DEFAULT_COSTS, capital: 1e5, cost_pct: 0.05 },
          start: null,
          until: null,
        },
        split: null,
      },
    });
    renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(liveEngine().trades).toEqual([
        { entry: 1, exit: 2, entryPrice: 10, exitPrice: 11, side: 'long', ret: 0.1 },
      ]);
    });
    act(() => {
      useStrategyStore.setState({ showTrades: false });
    });
    await waitFor(() => {
      expect(liveEngine().trades).toEqual([]);
    });
    act(() => {
      useStrategyStore.setState({ showTrades: true });
    });
    await waitFor(() => {
      expect(liveEngine().trades).toHaveLength(1);
    });
    act(() => {
      // Another strategy in the tab: the last run is not its own.
      useStrategyStore.setState({
        current: { source: 'example', name: 'y', revision: 0, strategy: { ...strategy } },
      });
    });
    await waitFor(() => {
      expect(liveEngine().trades).toEqual([]);
    });
    act(() => {
      useStrategyStore.setState({
        current: { source: 'example', name: 'x', revision: 0, strategy },
      });
      useChartStore.getState().setInterval('1W');
    });
    await waitFor(() => {
      expect(liveEngine().trades).toEqual([]); // another interval than the run's
    });
    useStrategyStore.setState(useStrategyStore.getInitialState());
  });

  it('draws no signals or gaps of the next symbol on the bars of the one still shown (V5a-5)', async () => {
    let release: () => void = () => undefined;
    const slow = new Promise<void>((resolve) => {
      release = resolve;
    });
    let signalAsks = 0;
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': async (url) => {
        const symbol = url.searchParams.get('symbol') ?? '';
        if (symbol === 'AAPL') await slow; // the index's bars (the same dates) stay meanwhile
        return jsonResponse(barsBody(symbol, '1D', AAPL_BARS));
      },
      '/api/strategy-profiles': {
        body: [
          {
            id: 'position',
            label: 'Position',
            description: '',
            decision_intervals: ['1D'],
            context_intervals: ['1W'],
            cap_period: 'month',
            default_max_trades: 10,
            overnight: true,
          },
        ],
      },
      '/api/strategies/signals': (_url, init) => {
        signalAsks += 1;
        const { symbol } = JSON.parse(init?.body as string) as { symbol: string };
        return jsonResponse({
          symbol,
          interval: '1D',
          bars: 3,
          long_entry: ['2026-11-19'],
          long_exit: [],
          short_entry: [],
          short_exit: [],
          conflict: [],
        });
      },
      '/api/analysis/gaps': (url) => {
        const symbol = url.searchParams.get('symbol') ?? '';
        // AAPL's gaps never come: the index's must not stand in for them.
        if (symbol === 'AAPL') return new Promise<Response>(() => undefined);
        const gap = { time: '2026-11-19', direction: 'up', kind: 'full', top: 5000, bottom: 4990 };
        return jsonResponse({
          gaps: [{ ...gap, size_pct: 0.2, filled_time: null, fill_price: null }],
        });
      },
      '/api/forecast': (url) =>
        jsonResponse({
          symbol: url.searchParams.get('symbol'),
          model: 'c',
          auto: true,
          params: {},
          last_time: '2026-11-20',
          last_close: 100,
          levels: [],
          horizons: [],
          validation: [],
          coefficients: [],
          tuning: [],
        }),
    });
    useStructureStore.setState({ gaps: true, forecast: true });
    useStrategyStore.setState({
      profile: 'position',
      show: true,
      current: {
        source: 'example',
        name: 'x',
        revision: 0,
        strategy: { kind: 'python', profile: 'position', module: 'm', description: '' },
      },
    });
    useChartStore.setState({ symbol: '^GSPC', interval: '1D' });
    renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(liveEngine().signals).toHaveLength(1);
      expect(liveEngine().gapZones).toHaveLength(1);
      expect(liveEngine().forecast).not.toBeNull();
    });
    act(() => {
      useChartStore.getState().setSymbol('AAPL');
    });
    await waitFor(() => {
      expect(signalAsks).toBe(2);
    });
    await new Promise((resolve) => setTimeout(resolve, 50));
    // AAPL's signals and forecast are in, its bars are not: nothing on the index's candles.
    expect(liveEngine().signals).toEqual([]);
    expect(liveEngine().forecast).toBeNull();
    release();
    await waitFor(() => {
      expect(liveEngine().signals).toEqual([{ index: 1, kind: 'long_entry' }]);
    });
    // AAPL's bars are in, its gaps are not: the index's zones are gone.
    expect(liveEngine().gapZones).toEqual([]);
    useStrategyStore.setState(useStrategyStore.getInitialState());
    useStructureStore.setState(useStructureStore.getInitialState());
  });

  it('keeps the signals while the same symbol loads with another transform', async () => {
    let release: () => void = () => undefined;
    const slow = new Promise<void>((resolve) => {
      release = resolve;
    });
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': async (url) => {
        if (url.searchParams.get('transform') === 'heikin_ashi') await slow;
        return jsonResponse(barsBody('AAPL', '1D', AAPL_BARS));
      },
      '/api/strategy-profiles': {
        body: [
          {
            id: 'position',
            label: 'Position',
            description: '',
            decision_intervals: ['1D'],
            context_intervals: ['1W'],
            cap_period: 'month',
            default_max_trades: 10,
            overnight: true,
          },
        ],
      },
      '/api/strategies/signals': () =>
        jsonResponse({
          symbol: 'AAPL',
          interval: '1D',
          bars: 3,
          long_entry: ['2026-11-19'],
          long_exit: [],
          short_entry: [],
          short_exit: [],
          conflict: [],
        }),
    });
    useStrategyStore.setState({
      profile: 'position',
      show: true,
      current: {
        source: 'example',
        name: 'x',
        revision: 0,
        strategy: { kind: 'python', profile: 'position', module: 'm', description: '' },
      },
    });
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(liveEngine().signals).toHaveLength(1);
    });
    act(() => {
      useChartStore.getState().setChartType('heikin_ashi');
    });
    await new Promise((resolve) => setTimeout(resolve, 50));
    // The same symbol's bars on the same dates: its signals stay.
    expect(liveEngine().signals).toEqual([{ index: 1, kind: 'long_entry' }]);
    release();
    useStrategyStore.setState(useStrategyStore.getInitialState());
    useChartStore.setState({ chartType: useChartStore.getInitialState().chartType });
  });

  it('counts 1D on the exchange clock once the symbol list is in', async () => {
    let release: () => void = () => undefined;
    const symbols = new Promise<void>((resolve) => {
      release = resolve;
    });
    // New York (EST): the 13th's close, then the 14th's after-hours on both sides of 00:00 UTC.
    const minutes = [1_768_334_400, 1_768_433_400, 1_768_437_000].map((time) => ({
      time,
      open: 1,
      high: 1,
      low: 1,
      close: 1,
      volume: 1,
    }));
    stubApi({
      '/api/symbols': async () => {
        await symbols;
        return jsonResponse(SYMBOLS);
      },
      '/api/quotes': { body: QUOTES },
      '/api/bars': (url) => {
        const interval = url.searchParams.get('interval') ?? '';
        return jsonResponse(barsBody('AAPL', interval, interval === '1m' ? minutes : AAPL_BARS));
      },
    });
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    renderWithQuery(<ChartArea />);
    act(() => {
      useChartStore.getState().selectRange('1D');
    });
    await waitFor(() => {
      expect(liveEngine().calls.at(-1)?.bars).toHaveLength(3);
    });
    await new Promise((resolve) => setTimeout(resolve, 50));
    release();
    await waitFor(() => {
      expect(liveEngine().ranges.length).toBeGreaterThan(0);
    });
    // The 14th in New York: both after-hours bars, not only the one past 00:00 UTC.
    expect(liveEngine().ranges.at(-1)).toEqual({ from: 0.5, to: 2 + 5 });
  });

  it('scrolls to a bar of the symbol switched to, not of the one shown before', async () => {
    // The index's bars start two days later: a click's date sits elsewhere among them.
    const index = AAPL_BARS.map((bar, i) => ({ ...bar, time: `2026-11-${String(20 + i)}` }));
    let release: () => void = () => undefined;
    const slow = new Promise<void>((resolve) => {
      release = resolve;
    });
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': async (url) => {
        const symbol = url.searchParams.get('symbol') ?? '';
        const interval = url.searchParams.get('interval') ?? '';
        if (symbol === 'AAPL') {
          await slow; // still loading while the chart keeps the index's bars
          return jsonResponse(barsBody('AAPL', interval, AAPL_BARS));
        }
        return jsonResponse(barsBody(symbol, interval, index));
      },
    });
    useChartStore.setState({ symbol: '^GSPC', interval: '1D' });
    renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(liveEngine().calls.at(-1)?.bars).toHaveLength(3);
    });
    act(() => {
      useChartStore.getState().setSymbol('AAPL');
      useChartDataStore.getState().focusBar('2026-11-20'); // the index's first bar, AAPL's last
    });
    expect(liveEngine().shownBar).toBeNull(); // not on the index's bars
    release();
    await waitFor(() => {
      expect(liveEngine().shownBar).toBe(2);
    });
    // A bar that is not there drops the request: a later page does not scroll to it.
    act(() => {
      liveEngine().shownBar = null;
      useChartDataStore.getState().focusBar('2026-11-25');
    });
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(liveEngine().shownBar).toBeNull();
  });

  describe('history paging', () => {
    /** `count` consecutive calendar days ending 2026-11-20 (weekends included, for simplicity). */
    const days = (count: number) =>
      Array.from({ length: count }, (_, i) => {
        const time = new Date(Date.UTC(2026, 10, 20 - (count - 1 - i))).toISOString().slice(0, 10);
        return { time, open: 10, high: 11, low: 9, close: 10.5, volume: 100 };
      });

    /** Serve `all` in pages of `size` bars, newest first, honouring `before=`. */
    function stubPaged(all: ReturnType<typeof days>, size: number): void {
      stubApi({
        '/api/symbols': { body: SYMBOLS },
        '/api/bars': (url) => {
          const before = url.searchParams.get('before');
          const interval = url.searchParams.get('interval') ?? '';
          const transform = url.searchParams.get('transform') ?? 'none';
          requested.push(`${interval} ${transform} ${before ?? '-'}`);
          const end =
            before === null
              ? all.length
              : all.findIndex((bar) => Date.parse(`${bar.time}T00:00:00Z`) / 1000 >= +before);
          const page = all.slice(Math.max(end - size, 0), end);
          return jsonResponse({
            ...barsBody('AAPL', interval, page),
            has_more_before: end - size > 0,
          });
        },
      });
    }

    it('loads the older page when the user scrolls near the first bar, keeping the view', async () => {
      const all = days(30);
      stubPaged(all, 20);
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(20);
      });

      act(() => {
        liveEngine().scrollTo({ from: LOAD_OLDER_THRESHOLD + 1, to: 100 });
      });
      expect(requested).toHaveLength(1); // far from the edge: nothing to load

      act(() => {
        liveEngine().scrollTo({ from: 3, to: 19 });
      });
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(30);
      });
      const cursor = String(Date.parse(`${all[10]?.time ?? ''}T00:00:00Z`) / 1000);
      expect(requested).toEqual(['1D none -', `1D none ${cursor}`]);
      expect(liveEngine().calls.at(-1)?.options.resetView).toBe(false);
      expect(
        liveEngine()
          .calls.at(-1)
          ?.bars.map((b) => b.time),
      ).toEqual(all.map((b) => b.time));

      // History is exhausted: scrolling to the edge again requests nothing.
      act(() => {
        liveEngine().scrollTo({ from: 0, to: 19 });
      });
      expect(requested).toHaveLength(2);
    });

    it('loads older pages until a trade picked in the results is in, then shows it', async () => {
      const all = days(70);
      stubPaged(all, 20);
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(20);
      });
      const old = all[5]?.time ?? '';
      act(() => {
        useChartDataStore.getState().focusBar(old);
      });
      await waitFor(() => {
        expect(liveEngine().shownBar).toBe(5); // three pages back, the 6th bar of all
      });
      expect(requested).toHaveLength(4);
    });

    it('asks once for a page that fails, for a bar and for a range button (WV9)', async () => {
      let older = 0;
      stubApi({
        '/api/symbols': { body: SYMBOLS },
        '/api/bars': async (url) => {
          if (url.searchParams.get('before') !== null) {
            older += 1;
            await new Promise((resolve) => setTimeout(resolve, 5)); // the chart sees it loading
            return jsonResponse({ detail: 'down' }, 502);
          }
          return jsonResponse({
            ...barsBody('AAPL', url.searchParams.get('interval') ?? '', days(20)),
            has_more_before: true,
          });
        },
      });
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(20);
      });
      const quiet = () => new Promise((resolve) => setTimeout(resolve, 100));
      act(() => {
        useChartDataStore.getState().focusBar('2020-01-02');
      });
      await act(quiet);
      expect(older).toBe(1);
      expect(liveEngine().shownBar).toBeNull();
      act(() => {
        useChartStore.getState().selectRange('1Y');
      });
      await act(quiet);
      expect(older).toBe(2);
    });

    it('goes to an old bar though the loaded ones are being read again when it is asked (WV9)', async () => {
      const all = days(30);
      stubPaged(all, 20);
      const paged = globalThis.fetch;
      let release: () => void = () => undefined;
      const { client } = renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(20);
      });
      for (const changed of [false, true]) {
        const held = new Promise<void>((resolve) => {
          release = resolve;
        });
        vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
          if (input.includes('before=')) return paged(input, init);
          if (input.includes('/api/bars')) await held;
          const last = all.at(-1);
          if (changed && last !== undefined) last.close += 1;
          return paged(input, init);
        });
        act(() => {
          void client.invalidateQueries({ queryKey: ['bars'] });
        });
        const at = String(all[changed ? 2 : 5]?.time);
        act(() => {
          useChartDataStore.getState().focusBar(at);
        });
        release();
        await waitFor(() => {
          expect(liveEngine().shownBar).toBe(changed ? 2 : 5);
        });
        client.setQueriesData<{ pages: unknown[]; pageParams: unknown[] }>(
          { queryKey: ['bars'] },
          (old) => old && { pages: old.pages.slice(0, 1), pageParams: old.pageParams.slice(0, 1) },
        );
        await waitFor(() => {
          expect(liveEngine().calls.at(-1)?.bars).toHaveLength(20);
        });
      }
    });

    it('loads older pages until an earlier period is in, and draws it from its bar on (WV2)', async () => {
      const all = days(70);
      stubPaged(all, 20);
      const day = (i: number) => String(all[i]?.time);
      const [a, b, over] = [all[5]?.close ?? 0, all[8]?.close ?? 0, all[60]?.close ?? 0];
      useChartStore.setState({ periods: [{ start: day(5), end: day(8), over: day(60) }] });
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().periods[0]?.values).toHaveLength(4);
      });
      expect(requested).toHaveLength(4);
      expect(liveEngine().periods[0]?.over).toBe(60);
      expect(liveEngine().periods[0]?.values[0]).toBeCloseTo(over, 9);
      expect(liveEngine().periods[0]?.values[3]).toBeCloseTo((over * b) / a, 9);

      // The bar under the crosshair names the old one drawn there; past its end it says so.
      const legend = () => screen.getByRole('list', { name: 'Earlier periods' }).textContent;
      act(() => {
        liveEngine().hover(63);
      });
      expect(legend()).toContain(formatDay(day(8)));
      expect(legend()).toMatch(/[+−]?\d+\.\d\d%, now [+−]?\d+\.\d\d%$/);
      act(() => {
        liveEngine().hover(59);
      });
      expect(legend()).toMatch(/—$/);

      // A replay draws only what it has reached.
      act(() => {
        useReplayStore.getState().start('AAPL');
        useReplayStore.getState().setCursor(day(59), true);
      });
      await waitFor(() => {
        expect(liveEngine().periods).toEqual([{ values: [], over: 0 }]);
      });
      expect(legend()).toContain('no bar here yet to draw it from');
      fireEvent.click(screen.getByRole('button', { name: /^Remove the period / }));
      expect(useChartStore.getState().periods).toEqual([]);
    });

    it('asks once for the bars of a period from before the history (WV2)', async () => {
      const all = days(30);
      stubPaged(all, 20);
      useChartStore.setState({
        periods: [{ start: '2001-01-01', end: '2001-12-31', over: String(all[25]?.time) }],
      });
      renderWithQuery(<ChartArea />);
      expect(await screen.findByText('no bars that far back')).toBeInTheDocument();
      expect(requested).toHaveLength(2); // the newest page and the only older one
      expect(liveEngine().periods[0]?.values).toEqual([]);
    });

    it('goes on loading for a period after a page that was left or that failed (WV2)', async () => {
      const all = days(70);
      stubPaged(all, 20);
      const paged = globalThis.fetch;
      let fail = 0;
      let held = true;
      vi.stubGlobal('fetch', (input: string, init?: RequestInit) => {
        if (!input.includes('before=')) return paged(input, init);
        if (held) return new Promise<Response>(() => undefined);
        if (fail > 0) {
          fail -= 1;
          requested.push('failed');
          return Promise.resolve(new Response('{}', { status: 500 }));
        }
        return paged(input, init);
      });
      const day = (i: number) => String(all[i]?.time);
      useChartStore.setState({ periods: [{ start: day(5), end: null, over: day(60) }] });
      renderWithQuery(<ChartArea />);
      expect(await screen.findByText('its bars are not loaded yet')).toBeInTheDocument();

      // Left for another interval with the page on its way, and back.
      act(() => {
        useChartStore.getState().setInterval('1W');
      });
      await waitFor(() => {
        expect(requested.at(-1)).toBe('1W none -');
      });
      held = false;
      fail = 1;
      act(() => {
        useChartStore.getState().setInterval('1D');
      });
      await waitFor(() => {
        expect(requested.at(-1)).toBe('failed');
      });
      // Asked for once, not again and again; the next one the user scrolls to brings the rest.
      expect(await screen.findByText('its bars are not loaded yet')).toBeInTheDocument();
      expect(requested.filter((r) => r === 'failed')).toHaveLength(1);
      act(() => {
        liveEngine().scrollTo({ from: 3, to: 19 });
      });
      await waitFor(() => {
        expect(liveEngine().periods[0]?.values).toHaveLength(55);
      });
    });

    it('loads nothing for a period too far back to reach, and says so (WV2)', async () => {
      const all = days(70);
      stubPaged(all, 20);
      const over = String(all[60]?.time);
      useChartStore.setState({ periods: [{ start: '1700-01-01', end: '1700-12-31', over }] });
      renderWithQuery(<ChartArea />);
      expect(await screen.findByText('too far back for this interval')).toBeInTheDocument();
      expect(requested).toEqual(['1D none -']);
    });

    it('stands the cursors on their dates, and moves one dragged on the chart (WV2)', async () => {
      const all = days(30);
      stubPaged(all, 30);
      const day = (i: number) => String(all[i]?.time);
      useCursorStore.setState({ A: day(3), B: '2031-01-01' });
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().shownCursors).toEqual([{ name: 'A', index: 3, time: day(3) }]);
      });
      expect(useChartDataStore.getState().data?.cursors).toEqual({ A: 3, B: null });
      act(() => {
        liveEngine().dragCursor('A', day(7));
      });
      expect(useCursorStore.getState().A).toBe(day(7));
      expect(liveEngine().shownCursors).toEqual([{ name: 'A', index: 7, time: day(7) }]);
      act(() => {
        useCursorStore.getState().clear();
      });
    });

    it('loads older pages until a range button is covered, then shows that range', async () => {
      const all = days(800);
      stubPaged(all, 300);
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(300);
      });

      act(() => {
        useChartStore.getState().selectRange('YTD');
      });
      // 2026-01-01 … 2026-11-20 is 324 days: one older page is needed.
      await waitFor(() => {
        expect(liveEngine().ranges).toHaveLength(1);
      });
      expect(requested).toHaveLength(2);
      const loaded = liveEngine().calls.at(-1)?.bars ?? [];
      expect(loaded).toHaveLength(600);
      const first = loaded.findIndex((bar) => bar.time === '2026-01-01');
      expect(liveEngine().ranges[0]).toEqual({ from: first - 0.5, to: 599 + 5 });
      expect(useChartStore.getState()).toMatchObject({ interval: '1D', range: 'YTD' });
    });

    it('asks the backend for Heikin Ashi bars and swaps the series type', async () => {
      stubPaged(days(10), 20);
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(10);
      });

      act(() => {
        useChartStore.getState().setChartType('heikin_ashi');
      });
      await waitFor(() => {
        expect(requested).toEqual(['1D none -', '1D heikin_ashi -']);
      });
      expect(liveEngine().chartTypes.at(-1)).toBe('heikin_ashi');

      act(() => {
        useChartStore.getState().setChartType('line');
      });
      expect(liveEngine().chartTypes.at(-1)).toBe('line');
      act(() => {
        useChartStore.getState().setLineSource('high');
      });
      expect(liveEngine().lineSource).toBe('high');
      // Line is drawn from plain bars again (tests disable the cache, so they are refetched).
      await waitFor(() => {
        expect(requested.at(-1)).toBe('1D none -');
      });
    });

    it('passes the scale mode and auto-fit to the chart', async () => {
      stubPaged(days(10), 20);
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(10);
      });
      act(() => {
        useChartStore.getState().toggleScaleMode('log');
        useChartStore.getState().setAutoScale(false);
      });
      expect(liveEngine().scales.at(-1)).toEqual({ mode: 'log', autoScale: false });

      // A double-click on the price axis turns auto-fit back on: the toggle follows.
      act(() => {
        liveEngine().emitAutoScale(true);
      });
      expect(useChartStore.getState().autoScale).toBe(true);
    });

    it('offers a jump back to the latest bar after scrolling into the past', async () => {
      stubPaged(days(10), 20);
      const user = userEvent.setup();
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(10);
      });
      expect(screen.queryByRole('button', { name: 'Scroll to the latest bar' })).toBeNull();

      act(() => {
        liveEngine().scrollTo({ from: 0, to: 5 });
      });
      await user.click(screen.getByRole('button', { name: 'Scroll to the latest bar' }));
      expect(liveEngine().scrolledToLatest).toBe(1);

      act(() => {
        liveEngine().scrollTo({ from: 3, to: 14 });
      });
      expect(screen.queryByRole('button', { name: 'Scroll to the latest bar' })).toBeNull();
    });

    it('a replay that jumps back stands on its latest bar: no jump is offered', async () => {
      stubPaged(days(20), 20);
      renderWithQuery(<ChartArea />);
      await waitFor(() => {
        expect(liveEngine().calls.at(-1)?.bars).toHaveLength(20);
      });
      // As the library does: the range is reported while the bars are being set.
      const engine = liveEngine();
      const setBars = engine.setBars.bind(engine);
      engine.setBars = (bars, options) => {
        setBars(bars, options);
        engine.scrollTo({ from: 0, to: bars.length - 0.5 });
      };
      act(() => {
        useReplayStore.getState().start('AAPL');
        useReplayStore.getState().setCursor(days(20)[8]?.time ?? '', true);
      });
      await waitFor(() => {
        expect(engine.calls.at(-1)?.bars).toHaveLength(9);
      });
      expect(screen.queryByRole('button', { name: 'Scroll to the latest bar' })).toBeNull();
    });
  });
});

describe('ChartArea status', () => {
  it("says why a synthetic symbol's bars are a placeholder; a market keeps the generic note", async () => {
    const copy = {
      symbol: 'SYN:CP',
      display: 'SYN:CP',
      name: 'Apple, shuffled',
      type: 'synthetic',
      group: 'Synthetic',
      exchange: 'Synthetic',
      has_volume: false,
      decimals: 2,
    };
    const home = { ...copy, symbol: 'SYN:HOME', display: 'SYN:HOME', name: 'Homes' };
    stubApi({
      '/api/symbols': { body: [...SYMBOLS, copy, home] },
      '/api/quotes': { body: QUOTES },
      '/api/bars': (url) => {
        const symbol = url.searchParams.get('symbol') ?? '';
        const warning =
          {
            'SYN:CP':
              'No data for AAPL: a flat placeholder at 100, until it can be fetched (offline)',
            'SYN:HOME': 'dwelling: Serving cached data; refresh failed: (timeout)',
          }[symbol] ?? 'AAPL: the refresh failed';
        return jsonResponse({
          ...barsBody(symbol, '1D', AAPL_BARS),
          stale: true,
          warnings: [warning],
        });
      },
    });
    useChartStore.setState({ symbol: 'SYN:CP' });
    renderWithQuery(<ChartArea />);
    const status = await within(legend()).findByText(
      'No data for AAPL: a flat placeholder at 100, until it can be fetched',
    );
    expect(status).toHaveAttribute('role', 'status');
    expect(within(legend()).queryByText(/offline/)).toBeNull();
    act(() => {
      useChartStore.getState().setSymbol('AAPL');
    });
    expect(await within(legend()).findByText('Cached data (refresh failed)')).toBeInTheDocument();
    // Another synthetic symbol's stale data keeps the generic note too.
    act(() => {
      useChartStore.getState().setSymbol('SYN:HOME');
    });
    expect(await within(legend()).findByText(/Homes/)).toBeInTheDocument();
    expect(await within(legend()).findByText('Cached data (refresh failed)')).toBeInTheDocument();
    expect(within(legend()).queryByText(/Serving cached data/)).toBeNull();
  });
});

describe('alert lines (QW3)', () => {
  afterEach(() => {
    useReplayStore.setState(useReplayStore.getInitialState());
    useSettingsStore.setState(useSettingsStore.getInitialState());
  });

  it("draws the symbol's active price alerts, saves a drag, and hides them in a replay", async () => {
    const other = (id: string, over: object) => ({ ...PRICE_ALERT, id, ...over });
    const moved: unknown[] = [];
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/bars': { body: barsBody('AAPL', '1D', AAPL_BARS) },
      '/api/alerts/a1': (_url, init) => {
        moved.push(JSON.parse(init?.body as string));
        return jsonResponse(PRICE_ALERT);
      },
    });
    useDrawingStore.setState({ symbol: 'AAPL' }); // its drawings are read (App does it)
    const { client } = renderWithQuery(<ChartArea />);
    client.setQueryDefaults(['alerts'], { gcTime: Infinity });
    act(() => {
      client.setQueryData(
        ['alerts'],
        parseAlerts(
          alertsBody(
            1,
            [],
            [
              PRICE_ALERT,
              other('paused', { active: false }),
              other('msft', { symbol: 'MSFT' }),
              other('timed', { rule: { kind: 'time', at: '15:55', before_close: true } }),
              other('stop', { plan: true, rule: { ...PRICE_ALERT.rule, level: 150 } }),
            ],
          ),
        ),
      );
    });
    const shown = () =>
      liveEngine()
        .alertLines.priceAxisViews()
        .map((v) => v.text());
    await waitFor(() => {
      expect(shown()).toEqual(['200', '150']);
    });

    const el = liveEngine().element();
    const fire = (target: EventTarget, type: string, y: number) => {
      target.dispatchEvent(new MouseEvent(type, { clientX: 5, clientY: y, bubbles: true }));
    };
    act(() => {
      fire(el, 'pointerdown', 50); // the plan's, at 150: not dragged
      fire(el, 'pointermove', 20);
      fire(window, 'pointerup', 20);
      fire(el, 'pointerdown', 1); // 200 is at y = 0
      fire(el, 'pointermove', 20);
      fire(window, 'pointerup', 20);
    });
    await waitFor(() => {
      expect(moved).toEqual([
        expect.objectContaining({
          title: 'AAPL crossing up 180',
          rule: { ...PRICE_ALERT.rule, level: 180 },
        }),
      ]);
    });
    expect(shown()).toEqual(['180', '150']);

    act(() => {
      useReplayStore.getState().start('AAPL');
      useReplayStore.getState().setCursor('2026-11-19', true);
    });
    await waitFor(() => {
      expect(shown()).toEqual([]);
    });
    act(() => {
      useReplayStore.getState().exit();
    });
    await waitFor(() => {
      expect(shown()).toHaveLength(2);
    });
    const { chart, set } = useSettingsStore.getState();
    act(() => {
      set({ chart: { ...chart, marks: { ...chart.marks, alerts: false } } });
    });
    expect(shown()).toEqual([]);
  });
});

describe('news marks (E9)', () => {
  function stubNews(): void {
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
      '/api/news': { body: NEWS_BODY },
    });
  }

  afterEach(() => {
    useNewsStore.setState({ pick: null });
    useSettingsStore.setState({ news: NEWS_DEFAULTS });
  });

  it('marks the unusual news bars with their counts once the legend switch is on', async () => {
    stubNews();
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    renderWithQuery(<ChartArea />);
    const toggle = await within(legend()).findByRole('button', { name: 'News marks' });
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    expect(liveEngine().news).toEqual([]);
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'true');
    await waitFor(() => {
      expect(liveEngine().news).toEqual([{ index: 1, count: 2 }]);
    });
    await userEvent.click(toggle);
    await waitFor(() => {
      expect(liveEngine().news).toEqual([]);
    });
  });

  it('has no switch where there is no news: forex', async () => {
    stubNews();
    useChartStore.setState({ symbol: 'GBPUSD=X', interval: '1D' });
    renderWithQuery(<ChartArea />);
    await within(legend()).findByText('British Pound / US Dollar · 1D · FX');
    expect(within(legend()).queryByRole('button', { name: 'News marks' })).toBeNull();
  });

  it('opens the News tab on the bar clicked under its mark', async () => {
    stubNews();
    useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
    useSettingsStore.setState({ news: { ...NEWS_DEFAULTS, marks: true } });
    useUiStore.setState({ sidebarTab: 'watchlist' });
    renderWithQuery(<ChartArea />);
    await waitFor(() => {
      expect(liveEngine().news).toHaveLength(1);
    });
    const click = (logical: number, price: number) => {
      act(() => {
        liveEngine().clickListener?.({ logical, price, x: 0, y: 0 });
      });
    };
    click(1, 345); // on the candle, not under it
    click(2, 300); // under a bar without a mark
    expect(useUiStore.getState().sidebarTab).toBe('watchlist');
    click(1, 340); // under the bar's low of 343
    expect(useUiStore.getState().sidebarTab).toBe('news');
    expect(useNewsStore.getState().pick).toEqual({
      symbol: 'AAPL',
      interval: '1D',
      time: '2026-11-19',
    });
    click(2, 345); // with the tab open, any bar
    expect(useNewsStore.getState().pick?.time).toBe('2026-11-20');
    // Collapsed on a wide window (a floating flag left from a narrow one does not count).
    useUiStore.setState({ watchlist: { docked: false, floating: true } });
    click(0, 345);
    expect(useNewsStore.getState().pick?.time).toBe('2026-11-20');
    useUiStore.setState({ watchlist: { docked: true, floating: false } });
  });
});

describe('several charts (G9)', () => {
  beforeEach(() => {
    useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
    useReplayStore.setState(useReplayStore.getInitialState());
    setGrid('1x2');
  });

  afterEach(() => {
    setPointerChart(null);
    useReplayStore.setState(useReplayStore.getInitialState());
    useWorkspaceStore.setState(useWorkspaceStore.getInitialState());
    useLayoutStore.setState({ pending: {} });
  });

  /** The charts the grid shows. */
  function Grid() {
    const count = useWorkspaceStore((s) => GRID_CHARTS[s.grid]);
    return Array.from({ length: count }, (_, slot) => <ChartArea key={slot} slot={slot} />);
  }

  async function renderTwo() {
    stubBars();
    renderWithQuery(<Grid />);
    const live = () => engines.filter((e) => !e.disposed && e.calls.at(-1)?.bars.length === 3);
    await waitFor(() => {
      expect(live()).toHaveLength(2);
    });
    const groups = screen.getAllByRole('group', { name: /^Chart \d: / });
    const [first, second] = live();
    if (first === undefined || second === undefined) throw new Error('two engines expected');
    return { groups, first, second };
  }

  const close = (group: HTMLElement | undefined) =>
    group?.querySelector('[aria-label="Price legend"] [data-field="C"]')?.textContent;

  it('marks the bar at the same time under the other chart’s crosshair', async () => {
    const { groups, first, second } = await renderTwo();
    expect(groups[0]).toHaveAccessibleName(/^Chart 1: .+ 1D \(active\)$/);
    expect(groups[1]).toHaveAccessibleName(/^Chart 2: .+ 1D$/);

    fireEvent.pointerEnter(groups[1] as HTMLElement);
    act(() => {
      second.hover(1);
    });
    expect(first.syncedCrosshair).toBe(1);
    expect(close(groups[0])).toBe('349.21');
    expect(close(groups[1])).toBe('349.21');

    fireEvent.pointerLeave(groups[1] as HTMLElement);
    expect(first.syncedCrosshair).toBeNull();
    expect(close(groups[0])).toBe('342.56');
  });

  it('a bar asked of the active chart is not gone to by another that becomes active (WV9)', async () => {
    await renderTwo();
    act(() => {
      useChartDataStore.getState().focusBar('2026-11-19');
    });
    expect(engines.map((e) => e.shownBar)).toEqual([1, null]);
    act(() => {
      activateChart(1);
    });
    expect(engines.map((e) => e.shownBar)).toEqual([1, null]);
    act(() => {
      useChartDataStore.getState().focusBar('2026-11-18');
    });
    expect(engines.map((e) => e.shownBar)).toEqual([1, 0]);
  });

  it('a chart hidden by the grid keeps its view, unless another layout took its place', async () => {
    const pending = () => useLayoutStore.getState().pending[1];
    await renderTwo();
    act(() => {
      setGrid('1x1');
    });
    expect(pending()).toMatchObject({ symbol: 'AAPL', interval: '1D' });

    act(() => {
      useLayoutStore.setState({ pending: {} });
      setGrid('1x2');
    });
    await waitFor(() => {
      expect(screen.getAllByRole('group', { name: /^Chart \d: / })).toHaveLength(2);
    });
    // A layout of one chart opened, its hidden second chart on another symbol.
    const view = { symbol: 'MSFT', interval: '1W' as const, visibleRange: null, stretches: {} };
    act(() => {
      useWorkspaceStore.setState((s) => ({
        grid: '1x1',
        charts: s.charts.map((c, i) =>
          i === 1 && c ? { ...c, chart: { ...c.chart, symbol: 'MSFT', interval: '1W' } } : c,
        ),
      }));
      useLayoutStore.setState({ pending: { 1: view } });
    });
    expect(pending()).toEqual(view);
  });

  it('forgets a saved view its chart no longer shows', async () => {
    useLayoutStore.setState({
      pending: { 0: { symbol: 'MSFT', interval: '1D', visibleRange: null, stretches: {} } },
    });
    await renderTwo();
    expect(useLayoutStore.getState().pending[0]).toBeUndefined();
  });

  it('takes an earlier period off the chart it is on, in a replay too (WV2)', async () => {
    const period = { start: '2026-11-18', end: null, over: '2026-11-19' };
    useChartStore.setState({ periods: [period] });
    updateChart(1, { periods: [{ ...period, over: '2026-11-20' }] });
    const { groups } = await renderTwo();
    act(() => {
      useReplayStore.getState().start('AAPL');
      useReplayStore.getState().setCursor('2026-11-19', true);
    });
    const other = within(groups[1] as HTMLElement);
    fireEvent.click(await other.findByRole('button', { name: /^Remove the period / }));
    expect(useWorkspaceStore.getState().charts[1]?.chart.periods).toEqual([]);
    expect(useChartStore.getState().periods).toEqual([period]);
  });

  it('a replay on the active chart: the other one shows only the bars closed by its cursor', async () => {
    useSettingsStore.getState().set({ watermark: false });
    const { first, second } = await renderTwo();
    act(() => {
      useReplayStore.getState().start('AAPL');
      useReplayStore.getState().setCursor('2026-11-19', true);
    });
    await waitFor(() => {
      expect(second.calls.at(-1)?.bars).toHaveLength(2);
    });
    expect(first.calls.at(-1)?.bars).toHaveLength(2);
    // Both say the past they show, whatever the watermark setting (ER5).
    expect(first.display?.watermark).toBe('REPLAY · 19/11/2026');
    expect(second.display?.watermark).toBe('REPLAY · 19/11/2026');

    act(() => {
      useReplayStore.getState().exit();
    });
    await waitFor(() => {
      expect(second.calls.at(-1)?.bars).toHaveLength(3);
    });
    expect(first.display?.watermark).toBeNull();
  });
});
