import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { IndicatorInfo } from '../api/indicators.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { PRICE_ALERT } from '../test/alertsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { AlertDialog } from './AlertDialog.tsx';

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
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(posted).toEqual([]);
    await user.type(level, '-5');
    await user.click(screen.getByRole('button', { name: 'Create alert' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a price above 0.');
    expect(posted).toEqual([]);
  });
});
