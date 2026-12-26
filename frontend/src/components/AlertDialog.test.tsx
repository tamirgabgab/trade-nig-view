import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { parseAlerts } from '../api/alerts.ts';
import type { IndicatorInfo } from '../api/indicators.ts';
import { parseQuotes, useSymbols } from '../api/market.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { AlertDialog } from './AlertDialog.tsx';
import { symbolName } from './symbolName.ts';

const RSI: IndicatorInfo = {
  id: 'rsi',
  version: 1,
  name: 'Relative Strength Index',
  shortName: 'RSI',
  category: 'oscillators',
  categoryLabel: 'Oscillators',
  overlay: false,
  params: [],
  outputs: [],
  levels: [],
  levelFill: null,
  learnSlug: 'rsi',
  description: '',
  intradayOnly: false,
  higherInterval: true,
};

const line = (name: string, values: (number | null)[]) => ({
  name,
  label: name.toUpperCase(),
  plot: 'line' as const,
  style: {},
  color: '#000',
  lineWidth: 1,
  values,
  displayShift: 0,
  ahead: [],
  offset: 0,
  readable: true,
  lineStyle: undefined,
  shown: true,
});

let posted: unknown[] = [];

beforeEach(() => {
  posted = [];
  useUiStore.setState({ ...useUiStore.getInitialState(), modal: 'alert' });
  useChartStore.setState({ ...useChartStore.getInitialState(), symbol: 'AAPL', interval: '1h' });
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  const uid = useIndicatorStore.getState().add('rsi', { length: 14 });
  const instance = useIndicatorStore.getState().instances[0];
  if (instance === undefined) throw new Error('no instance');
  useChartDataStore.getState().setData({
    bars: [{ time: 1, open: 1, high: 2, low: 0.5, close: 190.456, volume: 1 }],
    decimals: 2,
    hasVolume: true,
    gaps: [],
    series: { symbol: 'AAPL', interval: '1h', adjusted: false, transform: 'heikin_ashi' },
    views: [
      {
        instance: { ...instance, uid },
        spec: RSI,
        params: { length: 14 },
        label: 'RSI 14',
        outputs: [line('rsi', [61.234]), line('rsi_ma', [55])],
        error: null,
        isFetching: false,
        note: null,
        benchmarkNote: null,
      },
    ],
  });
  stubApi({
    '/api/symbols': { body: [] },
    '/api/alerts': (_url, init) => {
      posted.push(JSON.parse(init?.body as string));
      return jsonResponse(PRICE_ALERT, 201);
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('AlertDialog', () => {
  it('opens at the level right-clicked on the chart (QW3)', () => {
    useUiStore.getState().openAlert(185.5);
    renderWithQuery(<AlertDialog />);
    expect(screen.getByRole('spinbutton', { name: 'Level' })).toHaveValue(185.5);
    expect(screen.getByRole('button', { name: 'Create alert' })).toBeInTheDocument();
  });

  it('takes that level at the symbol’s tick when fewer digits are shown (QW7)', async () => {
    const { data } = useChartDataStore.getState();
    if (data === null) throw new Error('no data');
    useChartDataStore.setState({ data: { ...data, decimals: 0 } }); // Settings › Numbers: fixed at 0
    stubApi({ '/api/symbols': { body: SYMBOLS } });
    useUiStore.getState().openAlert(185.25);
    function Symbols() {
      return useSymbols().data === undefined ? null : <AlertDialog />; // as over the chart
    }
    renderWithQuery(<Symbols />);
    expect(await screen.findByRole('spinbutton', { name: 'Level' })).toHaveValue(185.25);
  });

  it('fills the last price in once the bars are there, unless a level was typed (QW3)', async () => {
    const { data } = useChartDataStore.getState();
    if (data === null) throw new Error('no data');
    const user = userEvent.setup();
    const late = () => {
      useChartDataStore.getState().setData(data);
    };
    useChartDataStore.setState({ data: null });
    const { unmount } = renderWithQuery(<AlertDialog />);
    const level = () => screen.getByRole('spinbutton', { name: 'Level' });
    expect(level()).toHaveValue(null);
    act(late);
    expect(level()).toHaveValue(190.46);
    await user.clear(level());
    expect(level()).toHaveValue(null); // emptied by hand: it stays so
    unmount();
    act(() => {
      useChartDataStore.setState({ data: null });
    });
    renderWithQuery(<AlertDialog />);
    await user.type(level(), '180');
    act(late);
    expect(level()).toHaveValue(180);
  });

  it('changes a price alert from its line: its own values, saved in place (QW3)', async () => {
    const changed: unknown[] = [];
    stubApi({
      '/api/symbols': { body: [] },
      '/api/alerts/a1': (_url, init) => {
        changed.push([init?.method, JSON.parse(init?.body as string)]);
        return jsonResponse(PRICE_ALERT);
      },
    });
    const follow_up = { wait_min: 2, entry: 200, stop: 190, target: 230 };
    const [alert] = parseAlerts(
      alertsBody(1, [], [
        { ...PRICE_ALERT, title: 'AAPL breakout over 200', trigger: 'rearm', rearm_pct: 0.4,
          date: '2026-12-31', telegram: false, follow_up },
      ]),
    ).alerts; // prettier-ignore
    if (alert === undefined) throw new Error('no alert');
    useUiStore.getState().openAlert(alert);
    const user = userEvent.setup();
    renderWithQuery(<AlertDialog />);
    expect(screen.getByRole('dialog', { name: 'Edit alert on AAPL' })).toBeInTheDocument();
    expect(screen.queryByRole('combobox', { name: 'Watch' })).toBeNull(); // it stays a price's
    expect(screen.getByRole('combobox', { name: 'Condition' })).toHaveValue('crossing_up');
    const level = screen.getByRole('spinbutton', { name: 'Level' });
    await user.clear(level);
    await user.type(level, '205');
    await user.click(screen.getByRole('button', { name: 'Save alert' }));
    await waitFor(() => {
      expect(useUiStore.getState().modal).toBeNull();
    });
    expect(changed).toEqual([
      ['PATCH', { ...alert.body, title: 'AAPL breakout over 205', rule: { ...PRICE_ALERT.rule, level: 205 } }],
    ]); // prettier-ignore
    expect(useUiStore.getState().toast?.message).toBe('Changed alert: AAPL breakout over 205');
  });

  it('creates a price alert at the level it offers, the last close', async () => {
    const user = userEvent.setup();
    renderWithQuery(<AlertDialog />);
    expect(screen.getByRole('spinbutton', { name: 'Level' })).toHaveValue(190.46);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Condition' }), 'Crossing up');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    await waitFor(() => {
      expect(useUiStore.getState().modal).toBeNull();
    });
    expect(posted).toEqual([
      {
        symbol: 'AAPL',
        title: 'AAPL crossing up 190.46',
        trigger: 'once',
        active: true,
        rule: { kind: 'price', direction: 'crossing_up', level: 190.46 },
      },
    ]);
    expect(useUiStore.getState().toast?.message).toBe('Created alert: AAPL crossing up 190.46');
  });

  it('offers Ichimoku at its own bar: not the spans drawn off it, not the lagging span', () => {
    const data = useChartDataStore.getState().data;
    const view = data?.views[0];
    if (data === null || view === undefined) throw new Error('no data');
    useChartDataStore.getState().setData({
      ...data,
      views: [
        {
          ...view,
          label: 'Ichimoku',
          outputs: [
            line('tenkan', [10]),
            { ...line('chikou', [null]), offset: -25, readable: false },
            { ...line('span_a', [12]), offset: 25 },
            { ...line('cloud_a', [11]), style: { display: 'none' } },
          ],
        },
      ],
    });
    renderWithQuery(<AlertDialog />);
    const watch = screen.getByRole('combobox', { name: 'Watch' });
    const options = within(watch)
      .getAllByRole('option')
      .map((o) => o.textContent);
    expect(options).toContain('Ichimoku · TENKAN');
    expect(options).toContain('Ichimoku · CLOUD_A');
    expect(options).not.toContain('Ichimoku · CHIKOU');
    expect(options).not.toContain('Ichimoku · SPAN_A');
  });

  it("creates an indicator alert on the chart's interval, from its last value", async () => {
    const user = userEvent.setup();
    renderWithQuery(<AlertDialog />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Watch' }), 'RSI 14 · RSI');
    expect(screen.getByRole('spinbutton', { name: 'Value' })).toHaveValue(61.23);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Against' }), 'RSI 14 · RSI_MA');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Trigger' }), 'Every time');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toEqual({
      symbol: 'AAPL',
      title: 'AAPL 1h: RSI 14 · RSI crosses above RSI 14 · RSI_MA',
      trigger: 'every',
      active: true,
      rule: {
        kind: 'indicator',
        interval: '1h',
        adjusted: false, // the chart's series
        transform: 'heikin_ashi',
        extended: false,
        indicators: [{ id: 'rsi', params: { length: 14 } }],
        condition: {
          left: { indicator: 0, output: 'rsi', ago: 0 },
          op: 'crosses_above',
          right: { indicator: 0, output: 'rsi_ma', ago: 0 },
        },
      },
    });
  });

  it('LP8: an alert from an indicator on a longer interval watches that interval', async () => {
    const { data, setData } = useChartDataStore.getState();
    const view = data?.views[0];
    if (data === null || view === undefined) throw new Error('no view');
    setData({
      ...data,
      views: [{ ...view, instance: { ...view.instance, interval: '1D' }, label: 'RSI 14 (1D)' }],
    });
    const user = userEvent.setup();
    renderWithQuery(<AlertDialog />);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Watch' }), 'RSI 14 (1D) · RSI');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]).toMatchObject({
      rule: { interval: '1h', indicators: [{ id: 'rsi', params: { length: 14 }, interval: '1D' }] },
    });
  });

  it('offers an indicator whose benchmark did not load, not one with nothing to read', () => {
    const { data, setData } = useChartDataStore.getState();
    const view = data?.views[0];
    if (data === null || view === undefined) throw new Error('no view');
    setData({
      ...data,
      views: [
        { ...view, label: 'Beta 60', benchmarkNote: '1h bars of QQQ could not be loaded' },
        { ...view, label: 'MFI 14', note: 'No volume on SPX: MFI reads volume' },
      ],
    });
    renderWithQuery(<AlertDialog />);
    const watch = screen.getByRole('combobox', { name: 'Watch' });
    expect(watch).toHaveTextContent('Beta 60');
    expect(watch).not.toHaveTextContent('MFI 14');
  });

  it('offers no indicator alerts on bars under a minute', () => {
    useChartStore.setState({ interval: '5s' });
    renderWithQuery(<AlertDialog />);
    const watch = screen.getByRole('combobox', { name: 'Watch' });
    expect(
      within(watch)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual([
      'Price',
      // DT7's kinds run on the exchange's clock and the server's bars, never the chart's
      'Time of day',
      'Opening bell',
      "% move from yesterday's close",
      'ORB trigger',
      'Correlation break in a watchlist', // QB5: on the relationships lab's run
    ]);
    expect(screen.getByText(/Indicator alerts need a chart of 1m or longer/)).toBeVisible();
  });

  it('asks for a number on blur and does not send without one', async () => {
    const user = userEvent.setup();
    renderWithQuery(<AlertDialog />);
    const level = screen.getByRole('spinbutton', { name: 'Level' });
    await user.clear(level);
    await user.tab();
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a number.');
    // In its own field's row, which names it (QW2).
    expect(level).toHaveAccessibleDescription('Enter a number.');
    expect(screen.getByText('Level').parentElement).toContainElement(screen.getByRole('alert'));
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(posted).toEqual([]);
    await user.type(level, '-5');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a price above 0.');
    expect(level).toHaveFocus();
    expect(posted).toEqual([]);
  });
});

describe('AlertDialog on a symbol picked from a list (FL1)', () => {
  const asked: string[] = [];
  /** What /api/quotes answers: the test data's quotes, until a test holds or fails them. */
  let quotes: (symbol: string) => Promise<Response>;
  const level = () => screen.findByRole('spinbutton', { name: 'Level' });
  const open = (symbol: string) => {
    act(() => {
      useUiStore.getState().openModal('alert', symbol);
    });
  };
  /** The symbols are read with the app, before any list's menu. */
  function Page() {
    useSymbols();
    return (
      <>
        <button type="button">A row</button>
        <AlertDialog />
      </>
    );
  }
  const page = async () => {
    const { client } = renderWithQuery(<Page />);
    await waitFor(() => {
      expect(symbolName('^GSPC')).toBe('SPX');
    });
    return client;
  };

  beforeEach(() => {
    useUiStore.setState(useUiStore.getInitialState());
    asked.length = 0;
    quotes = (symbol) => jsonResponse(QUOTES.filter((q) => q.symbol === symbol));
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': (url) => {
        const symbol = url.searchParams.get('symbols') ?? '';
        asked.push(symbol);
        return quotes(symbol);
      },
      '/api/alerts': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse(PRICE_ALERT, 201);
      },
    });
  });

  it('has its name, its price at its decimals and no kind that reads the chart, and saves on it', async () => {
    const user = userEvent.setup();
    await page();
    open('GBPUSD=X');
    expect(await level()).toHaveValue(1.30809);
    expect(screen.getByRole('dialog', { name: 'Create alert on GBPUSD' })).toBeInTheDocument();
    const options = within(screen.getByRole('combobox', { name: 'Watch' })).getAllByRole('option');
    expect(options.map((o) => o.textContent)).toEqual([
      'Price',
      'Time of day',
      'Opening bell',
      "% move from yesterday's close",
      'ORB trigger',
      'Correlation break in a watchlist',
    ]);
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    await waitFor(() => {
      expect(posted).toEqual([
        {
          symbol: 'GBPUSD=X',
          title: 'GBPUSD crossing 1.30809',
          trigger: 'once',
          active: true,
          rule: { kind: 'price', direction: 'crossing', level: 1.30809 },
        },
      ]);
    });
  });

  it('waits for its own price, never the one of the symbol before it; the focus goes in and back', async () => {
    await page();
    open('GBPUSD=X');
    expect(await level()).toHaveValue(1.30809);
    act(() => {
      useUiStore.getState().closeModal('alert');
    });
    let answer: () => void = () => undefined;
    const now = quotes;
    quotes = (symbol) =>
      new Promise((resolve) => {
        answer = () => {
          resolve(now(symbol));
        };
      });
    screen.getByRole('button', { name: 'A row' }).focus();
    open('^GSPC');
    expect(screen.getByRole('dialog', { name: 'Create alert on SPX' })).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Loading…');
    expect(screen.queryByRole('spinbutton', { name: 'Level' })).toBeNull();
    answer();
    expect(await level()).toHaveValue(6910.39);
    expect(screen.queryByText('Loading…')).toBeNull();
    expect(screen.getByRole('combobox', { name: 'Watch' })).toHaveFocus();
    act(() => {
      useUiStore.getState().closeModal('alert');
    });
    expect(screen.getByRole('button', { name: 'A row' })).toHaveFocus();
  });

  it('reads a price kept from an earlier opening again before it offers it', async () => {
    const client = await page();
    client.setQueryDefaults(['quotes'], { gcTime: Infinity });
    const kept = parseQuotes([{ ...QUOTES[3], last: 1.2 }]);
    const minutesAgo = { updatedAt: Date.now() - 120_000 };
    client.setQueryData(['quotes', ['GBPUSD=X']], kept, minutesAgo);
    open('GBPUSD=X');
    expect(await level()).toHaveValue(1.30809);
  });

  it('opens with an empty level when the price cannot be read, and a later poll keeps what was typed', async () => {
    const user = userEvent.setup();
    quotes = () => jsonResponse({ detail: 'down' }, 500);
    const client = await page();
    open('GBPUSD=X');
    expect(await level()).toHaveValue(null);
    await user.type(await level(), '1.25');
    quotes = () => new Promise(() => undefined); // the next poll, on its way
    void client.refetchQueries({ queryKey: ['quotes'] });
    await waitFor(() => {
      expect(asked).toEqual(['GBPUSD=X', 'GBPUSD=X']);
    });
    expect(screen.getByRole('spinbutton', { name: 'Level' })).toHaveValue(1.25);
  });

  it('opens with an empty level for a symbol with no price', async () => {
    await page();
    open('TSLA');
    expect(await level()).toHaveValue(null);
    expect(screen.getByRole('dialog', { name: 'Create alert on TSLA' })).toBeInTheDocument();
  });

  it("opens the chart's own form for the chart's symbol, and asks for no quote", async () => {
    await page();
    open('AAPL');
    expect(screen.getByRole('spinbutton', { name: 'Level' })).toHaveValue(190.46);
    expect(screen.getByRole('option', { name: 'RSI 14 · RSI' })).toBeInTheDocument();
    expect(asked).toEqual([]);
  });
});
