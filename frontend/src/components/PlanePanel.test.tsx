import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { SeriesQuery } from '../api/indicators.ts';
import type { Plane, PlaneBody } from '../api/plane.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { PLANE_PAIRS, usePlaneStore } from '../store/planeStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PlanePanel } from './PlanePanel.tsx';
import { setSymbolNames } from './symbolName.ts';

const axis = (label: string) => ({
  label,
  kind: 'number' as const,
  values: [10, 20],
  lo: 0,
  hi: 100,
  lines: [],
});

const NUMBERS = ['RSI 14 RSI', 'Price vs SMA 20', 'volume'];

const asked: PlaneBody[] = [];

/** The numbers asked for, as the backend answers them. */
function answer(body: PlaneBody): Plane {
  const pair = body.of.kind === 'pair' ? [body.of.x, body.of.y] : null;
  const names = pair ?? NUMBERS;
  return {
    symbol: body.symbol,
    interval: '1D',
    adjusted: true,
    extended: false,
    time: ['2026-12-17', '2026-12-18'],
    quantities: names,
    x: axis(names[body.x] ?? ''),
    y: axis(names[body.y] ?? ''),
    met: '01',
    region: [],
    held: [],
    fixed: [],
  };
}

const SERIES: SeriesQuery = {
  symbol: 'AAPL',
  interval: '1h',
  adjusted: true,
  transform: 'none',
  extended: true,
};

const watcher = (id: string, title: string, rule: object = {}) => ({
  ...PRICE_ALERT,
  id,
  title,
  rule: { kind: 'watcher', interval: '1D', filters: { groups: [] }, ...rule },
});

function setUp() {
  asked.length = 0;
  stubApi({
    '/api/alerts': {
      body: alertsBody(
        1,
        [],
        [PRICE_ALERT, watcher('w1', 'Dip'), watcher('w2', 'My file', { strategy: 'mine' })],
      ),
    },
    '/api/expressions': { body: { expressions: [], functions: [], names: [] } },
    '/api/expressions/check': (_url, init) => {
      const { text } = JSON.parse(init?.body as string) as { text: string };
      return jsonResponse({ ok: true, text, kind: 'number', lookback: 1, price: false });
    },
    '/api/plane': (_url, init) => {
      const body = JSON.parse(init?.body as string) as PlaneBody;
      asked.push(body);
      return jsonResponse(answer(body));
    },
  });
  return userEvent.setup();
}

beforeEach(() => {
  usePlaneStore.setState(usePlaneStore.getInitialState());
  useReplayStore.setState(useReplayStore.getInitialState());
  useIndicatorStore.setState({ instances: [], seq: 0 });
  useChartDataStore.setState({
    data: { bars: [], decimals: 2, hasVolume: false, views: [], gaps: [], series: SERIES },
  });
});

afterEach(() => {
  useChartDataStore.setState(useChartDataStore.getInitialState());
  vi.unstubAllGlobals();
});

const show = () => screen.getByRole('combobox', { name: 'Show' });
const across = () => screen.getByRole('combobox', { name: 'Across' });
const up = () => screen.getByRole('combobox', { name: 'Up' });

describe('PlanePanel (LK10)', () => {
  it('puts any two numbers on the chart’s bars; a ready pair replaces them', async () => {
    const user = setUp();
    renderWithQuery(<PlanePanel />);
    await screen.findByRole('img', { name: /^rsi\(14\) across, adx\(14\) up/ });
    expect(asked[0]).toMatchObject({
      symbol: 'AAPL',
      of: {
        kind: 'pair',
        x: 'rsi(14)',
        y: 'adx(14)',
        condition: 'rsi(14) < 40 and adx(14) > 20',
        interval: '1h',
        extended: true,
        transform: 'none',
      },
      at: null,
    });
    const field = screen.getByRole('textbox', { name: 'True where (optional)' });
    await user.clear(field);
    await user.tab();
    await waitFor(() => {
      expect(asked.at(-1)?.of).toMatchObject({ condition: null });
    });
    expect(screen.getByLabelText('Start from')).toHaveDisplayValue('Your own pair');
    await user.selectOptions(screen.getByLabelText('Start from'), PLANE_PAIRS[2].name);
    await waitFor(() => {
      expect(asked.at(-1)?.of).toMatchObject({ y: 'change(rsi(14), 5)' });
    });
    expect(screen.getByRole('textbox', { name: 'Up' })).toHaveValue('change(rsi(14), 5)');
  });

  it('writes the symbol’s name over the plot and in its label, and asks for its ticker (FL1)', async () => {
    setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }]);
    useChartDataStore.setState((s) => ({
      data: s.data && { ...s.data, series: { ...SERIES, symbol: '^GSPC' } },
    }));
    setUp();
    renderWithQuery(<PlanePanel />);
    expect(await screen.findByRole('img', { name: /bars of SPX$/ })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /^SPX, / })).toBeInTheDocument();
    expect(asked[0]?.symbol).toBe('^GSPC');
  });

  it('shows a watcher’s numbers; the one of the other axis changes places with it', async () => {
    const user = setUp();
    renderWithQuery(<PlanePanel />);
    await within(show()).findByRole('option', { name: 'Dip' });
    // A Python strategy and a price alert have no rows.
    expect(
      within(show())
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Any two numbers', 'Dip']);
    await user.selectOptions(show(), 'Dip');
    await waitFor(() => {
      expect(across()).toHaveDisplayValue('RSI 14 RSI');
    });
    expect(asked.at(-1)).toMatchObject({ of: { kind: 'watcher', alert_id: 'w1' }, x: 0, y: 1 });
    await user.selectOptions(up(), 'volume');
    await waitFor(() => {
      expect(up()).toHaveDisplayValue('volume');
    });
    await user.selectOptions(across(), 'volume');
    await waitFor(() => {
      expect(across()).toHaveDisplayValue('volume');
    });
    expect(asked.at(-1)).toMatchObject({ x: 2, y: 0 });
    expect(up()).toHaveDisplayValue('RSI 14 RSI');
  });

  it('reads an Expression indicator on its own interval, and says when it is gone', async () => {
    setUp();
    useIndicatorStore.setState({
      instances: [
        {
          uid: 'e1',
          id: 'expr',
          visible: true,
          interval: '1D',
          params: { expression: 'close > 5', calendar: 'auto', zone: 'auto' },
          styles: {},
        },
      ] as never,
    });
    usePlaneStore.getState().show({ kind: 'expression', uid: 'e1' });
    renderWithQuery(<PlanePanel />);
    await screen.findByRole('img', { name: /across/ });
    // The chart shows the extended hours, but daily bars have none.
    expect(asked[0]?.of).toMatchObject({
      kind: 'expression',
      text: 'close > 5',
      interval: '1D',
      extended: false,
    });
    expect(show()).toHaveDisplayValue('close > 5');
    act(() => {
      useIndicatorStore.setState({ instances: [] });
    });
    expect(screen.getByRole('alert')).toHaveTextContent('This expression is not on the chart.');
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('goes back to the first two numbers of a rule that lost the ones picked', async () => {
    const user = setUp();
    usePlaneStore.setState({ target: { kind: 'watcher', alertId: 'w1' }, axes: [9, 0] });
    renderWithQuery(<PlanePanel />);
    await waitFor(() => {
      expect(across()).toHaveDisplayValue('RSI 14 RSI');
    });
    expect(up()).toHaveDisplayValue('Price vs SMA 20');
    await user.selectOptions(up(), 'RSI 14 RSI'); // it is across: the two change places
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({ x: 1, y: 0 });
    });
  });

  it('asks for a replay’s next bar once the one before is answered', async () => {
    setUp();
    const waiting: (() => void)[] = [];
    stubApi({
      '/api/alerts': { body: alertsBody(1, [], []) },
      '/api/expressions': { body: { expressions: [], functions: [], names: [] } },
      '/api/plane': (_url, init) => {
        const body = JSON.parse(init?.body as string) as PlaneBody;
        asked.push(body);
        return new Promise((done) => {
          waiting.push(() => {
            done(jsonResponse(answer(body)));
          });
        });
      },
    });
    const HOUR = 3600;
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: HOUR });
    renderWithQuery(<PlanePanel />);
    await waitFor(() => {
      expect(asked).toHaveLength(1);
    });
    for (const cursor of [2 * HOUR, 3 * HOUR, 4 * HOUR]) {
      act(() => {
        useReplayStore.setState({ cursor });
      });
    }
    expect(asked).toHaveLength(1);
    waiting[0]?.();
    await waitFor(() => {
      expect(asked.map((b) => b.at?.time)).toEqual([HOUR, 4 * HOUR]);
    });
    expect(screen.getByRole('img', { name: /across/ })).toBeInTheDocument();
    // Another rule does not wait.
    act(() => {
      usePlaneStore.getState().setPair({ x: 'close' });
    });
    await waitFor(() => {
      expect(asked).toHaveLength(3);
    });
  });

  it('ends at the bar of a replay of this symbol', async () => {
    setUp();
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: 1_700_000_000 });
    renderWithQuery(<PlanePanel />);
    await waitFor(() => {
      expect(asked[0]?.at).toEqual({ time: 1_700_000_000, interval: '1h' });
    });
    act(() => {
      useReplayStore.setState({ symbol: 'MSFT' });
    });
    await waitFor(() => {
      expect(asked.at(-1)?.at).toBeNull();
    });
  });
});
