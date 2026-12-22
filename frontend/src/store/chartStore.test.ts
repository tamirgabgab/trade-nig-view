import { EQUITY_COMPARE_DEFAULTS } from '../api/equityCompare.ts';
import {
  DEFAULT_INTERVAL,
  DEFAULT_SYMBOL,
  sanitizePersisted,
  useChartStore,
} from './chartStore.ts';

const DEFAULTS = {
  symbol: DEFAULT_SYMBOL,
  interval: DEFAULT_INTERVAL,
  chartType: 'candles',
  lineSource: 'close',
  scaleMode: 'normal',
  autoScale: true,
  adjusted: true,
  extended: false,
  spread: false,
  compare: [],
  equityCompare: null,
  backdrop: null,
};

describe('sanitizePersisted', () => {
  it('keeps valid values', () => {
    const saved = {
      symbol: '^GSPC',
      interval: '1W',
      chartType: 'heikin_ashi',
      lineSource: 'low',
      scaleMode: 'log',
      autoScale: false,
      adjusted: false,
      extended: true,
      spread: true,
      compare: ['SPY'],
      equityCompare: { ...EQUITY_COMPARE_DEFAULTS, time: 1_700_000_000, unit: 'money' },
      backdrop: 'grain',
    };
    expect(sanitizePersisted(saved)).toEqual(saved);
    expect(sanitizePersisted({ ...saved, backdrop: 'neon' }).backdrop).toBeNull();
  });

  it('reads a malformed Equity compare field as its default', () => {
    const read = sanitizePersisted({ equityCompare: { discount: 70, unit: 'x', time: 'a' } });
    expect(read.equityCompare).toEqual(EQUITY_COMPARE_DEFAULTS);
  });

  it('fills fields missing from a version-1 entry with defaults', () => {
    expect(sanitizePersisted({ symbol: 'NVDA', interval: '1h' })).toEqual({
      ...DEFAULTS,
      symbol: 'NVDA',
      interval: '1h',
    });
  });

  it('falls back to defaults for missing or malformed values', () => {
    expect(sanitizePersisted(undefined)).toEqual(DEFAULTS);
    expect(
      sanitizePersisted({
        symbol: '',
        interval: '7m',
        chartType: 'renko',
        lineSource: 'hl2',
        scaleMode: 'ln',
      }),
    ).toEqual(DEFAULTS);
    expect(sanitizePersisted({ symbol: 'X'.repeat(21), interval: 3 })).toEqual(DEFAULTS);
  });
});

describe('useChartStore', () => {
  beforeEach(() => {
    useChartStore.setState(useChartStore.getInitialState());
  });

  it('updates the selection and remembers display settings in localStorage', () => {
    const store = useChartStore.getState();
    store.setSymbol('NVDA');
    store.setInterval('1M');
    store.setChartType('line');
    store.setLineSource('open');
    store.toggleScaleMode('percent');

    expect(useChartStore.getState()).toMatchObject({ symbol: 'NVDA', interval: '1M' });
    const saved = JSON.parse(localStorage.getItem('chartlab.chart') ?? '{}') as {
      state: unknown;
      version: number;
    };
    expect(saved.version).toBe(2);
    expect(saved.state).toEqual({
      ...DEFAULTS,
      symbol: 'NVDA',
      interval: '1M',
      chartType: 'line',
      lineSource: 'open',
      scaleMode: 'percent',
    });
  });

  it('keeps % and log mutually exclusive and toggles back to a normal scale', () => {
    const { toggleScaleMode } = useChartStore.getState();
    toggleScaleMode('log');
    toggleScaleMode('percent');
    expect(useChartStore.getState().scaleMode).toBe('percent');
    toggleScaleMode('percent');
    expect(useChartStore.getState().scaleMode).toBe('normal');
  });

  it('keeps the indexed scale when a symbol is compared (LP7)', () => {
    useChartStore.setState({ symbol: 'AAPL', compare: [], scaleMode: 'indexed' });
    useChartStore.getState().addCompare('SPY');
    expect(useChartStore.getState()).toMatchObject({ compare: ['SPY'], scaleMode: 'indexed' });
  });

  it('switches a range to its interval and numbers every request', () => {
    const { selectRange } = useChartStore.getState();
    selectRange('5Y');
    expect(useChartStore.getState()).toMatchObject({
      interval: '1W',
      range: '5Y',
      rangeRequest: { id: '5Y', seq: 1 },
    });
    selectRange('5Y');
    expect(useChartStore.getState().rangeRequest).toEqual({ id: '5Y', seq: 2 });
  });

  it('forgets the range when the user picks another interval or symbol', () => {
    const store = useChartStore.getState();
    store.selectRange('1Y');
    store.setSymbol(DEFAULT_SYMBOL);
    expect(useChartStore.getState().range).toBe('1Y');
    store.setSymbol('MSFT');
    expect(useChartStore.getState()).toMatchObject({ range: null, rangeRequest: null });
    store.selectRange('1Y');
    store.setInterval('1h');
    expect(useChartStore.getState()).toMatchObject({ range: null, rangeRequest: null });
  });
});

describe('compare', () => {
  it('adds up to three other symbols, switches to the % scale, and removes them', () => {
    useChartStore.setState({ symbol: 'AAPL', compare: [], scaleMode: 'normal' });
    const { addCompare, removeCompare } = useChartStore.getState();
    addCompare('AAPL'); // the chart's own symbol
    expect(useChartStore.getState().compare).toEqual([]);
    for (const s of ['SPY', 'SPY', 'MSFT', 'NVDA', 'QQQ']) addCompare(s);
    expect(useChartStore.getState()).toMatchObject({
      compare: ['SPY', 'MSFT', 'NVDA'],
      scaleMode: 'percent',
    });
    removeCompare('MSFT');
    expect(useChartStore.getState().compare).toEqual(['SPY', 'NVDA']);
    // Opening a compared symbol as the chart takes it out of the comparison.
    useChartStore.getState().setSymbol('SPY');
    expect(useChartStore.getState().compare).toEqual(['NVDA']);
    expect(sanitizePersisted({ compare: ['A', 'A', 7, '', 'B', 'C', 'D'] }).compare).toEqual([
      'A',
      'B',
      'C',
    ]);
  });
});
