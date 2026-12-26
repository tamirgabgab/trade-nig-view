import { INDICATORS } from '../test/render.tsx';
import {
  alignToBars,
  computeBody,
  defaultParams,
  effectiveParams,
  instanceLabel,
  isActive,
  parseCompute,
  parseIndicatorList,
} from './indicators.ts';

const [SMA] = parseIndicatorList(INDICATORS);

const MA_CROSS = {
  id: 'ma_cross',
  version: 1,
  name: 'Moving Average Cross',
  short_name: 'MA Cross',
  category: 'moving_averages',
  category_label: 'Moving averages',
  overlay: true,
  params: [
    {
      name: 'fast_type',
      type: 'enum',
      default: 'sma',
      label: 'Fast MA type',
      min: null,
      max: null,
      step: null,
      options: ['sma', 'hma'],
      option_labels: ['SMA', 'HMA (Hull)'],
    },
    { name: 'fast_length', type: 'int', default: 9, label: 'Fast length', min: 1, max: 5000 },
    { name: 'floor', type: 'bool', default: false, label: 'Floor' },
  ],
  outputs: [
    { name: 'fast', label: 'Fast', plot: 'line', color: '#FF6D00', line_width: 2, style: {} },
    {
      name: 'crosses',
      label: 'Crosses',
      plot: 'markers',
      color: '#089981',
      line_width: 2,
      style: { up: '#089981', down: '#F23645' },
    },
  ],
  levels: [],
  learn_slug: 'ma-cross',
  description: '',
};
if (SMA === undefined) throw new Error('fixture');

describe('indicator registry', () => {
  it('parses the registry into camelCase specs', () => {
    const specs = parseIndicatorList(INDICATORS);
    expect(specs.map((s) => s.id)).toEqual(['sma', 'ema', 'wma', 'smma']);
    expect(SMA).toMatchObject({
      shortName: 'SMA',
      category: 'moving_averages',
      overlay: true,
      learnSlug: 'sma',
      outputs: [{ name: 'ma', label: 'SMA', plot: 'line', color: '#2962FF', lineWidth: 2 }],
    });
    expect(SMA.params[0]).toEqual({
      name: 'length',
      type: 'int',
      default: 9,
      label: 'Length',
      min: 1,
      max: 5000,
      step: 1,
      options: [],
      optionLabels: [],
      requires: null,
    });
  });

  it('parses enum display names and output style colours', () => {
    const [cross] = parseIndicatorList([MA_CROSS]);
    if (cross === undefined) throw new Error('fixture');
    expect(cross.params[0]).toMatchObject({
      options: ['sma', 'hma'],
      optionLabels: ['SMA', 'HMA (Hull)'],
    });
    expect(cross.outputs[1]).toMatchObject({
      plot: 'markers',
      style: { up: '#089981', down: '#F23645' },
    });
    // Labels that do not match the options fall back to the ids.
    const [bad] = parseIndicatorList([
      { ...MA_CROSS, params: [{ ...MA_CROSS.params[0], option_labels: ['only one'] }] },
    ]);
    expect(bad?.params[0]?.optionLabels).toEqual(['sma', 'hma']);
  });

  it('labels enums by their short display name and booleans only when on', () => {
    const [cross] = parseIndicatorList([MA_CROSS]);
    if (cross === undefined) throw new Error('fixture');
    expect(instanceLabel(cross, { fast_type: 'hma', fast_length: 9, floor: false })).toBe(
      'MA Cross HMA 9',
    );
    expect(instanceLabel(cross, { fast_type: 'sma', fast_length: 5, floor: true })).toBe(
      'MA Cross 5 Floor',
    );
  });

  it('parses a time param and labels it by its day, not while it is unset', () => {
    const anchor = { name: 'anchor', type: 'time', default: 0, label: 'Anchor', min: 0, max: 1e10 };
    const [avwap] = parseIndicatorList([
      { ...MA_CROSS, short_name: 'AVWAP', params: [anchor], outputs: [] },
    ]);
    if (avwap === undefined) throw new Error('fixture');
    expect(avwap.params[0]?.type).toBe('time');
    expect(instanceLabel(avwap, { anchor: 0 })).toBe('AVWAP');
    expect(instanceLabel(avwap, { anchor: 1_709_510_400 + 3600 })).toBe('AVWAP 04/03/2024');
  });

  it('leaves switched-off inputs and "none" out of the label', () => {
    const [rsi] = parseIndicatorList([
      {
        ...MA_CROSS,
        short_name: 'RSI',
        params: [
          { name: 'length', type: 'int', default: 14, label: 'Length' },
          {
            name: 'ma_type',
            type: 'enum',
            default: 'none',
            label: 'Smoothing',
            options: ['none', 'sma'],
            option_labels: ['None', 'SMA'],
          },
          { name: 'ma_length', type: 'int', default: 14, label: 'Length', requires: 'ma_type' },
          { name: 'bb', type: 'bool', default: false, label: 'BB', requires: 'ma_type' },
          { name: 'bb_mult', type: 'float', default: 2, label: 'Mult', requires: 'bb' },
        ],
      },
    ]);
    if (rsi === undefined) throw new Error('fixture');
    const bbMult = rsi.params[4];
    if (bbMult === undefined) throw new Error('fixture');
    expect(instanceLabel(rsi, defaultParams(rsi))).toBe('RSI 14');
    // bb stays true, but it is off while the smoothing that it needs is None.
    expect(isActive(rsi, bbMult, { ma_type: 'none', bb: true })).toBe(false);
    expect(instanceLabel(rsi, { ...defaultParams(rsi), ma_type: 'sma', ma_length: 9 })).toBe(
      'RSI 14 SMA 9',
    );
    expect(instanceLabel(rsi, { ...defaultParams(rsi), ma_type: 'sma', bb: true })).toBe(
      'RSI 14 SMA 14 BB 2',
    );
    // Outputs follow the same switches.
    const band = { requires: 'bb' };
    expect(isActive(rsi, band, defaultParams(rsi))).toBe(false);
    expect(isActive(rsi, band, { ...defaultParams(rsi), ma_type: 'sma', bb: true })).toBe(true);
    expect(isActive(rsi, { requires: null }, {})).toBe(true);
  });

  it('rejects malformed registry entries', () => {
    expect(() => parseIndicatorList({})).toThrow();
    expect(() => parseIndicatorList([{ ...INDICATORS[0], category: 3 }])).toThrow(/category/);
    // The registry names every category (ADR 0076): the frontend has no list of its own.
    expect(() => parseIndicatorList([{ ...INDICATORS[0], category_label: null }])).toThrow(
      /category_label/,
    );
    expect(() =>
      parseIndicatorList([{ ...INDICATORS[0], params: [{ name: 'x', type: 'date' }] }]),
    ).toThrow(/param type/);
  });

  it('fills defaults, drops unknown params and ignores values of the wrong type', () => {
    expect(defaultParams(SMA)).toEqual({ source: 'close', length: 9, offset: 0 });
    expect(effectiveParams(SMA, { length: 20, gone: 1, offset: 'x' })).toEqual({
      source: 'close',
      length: 20,
      offset: 0,
    });
  });

  it('labels an instance like the TradingView legend, offset only when set', () => {
    expect(instanceLabel(SMA, { source: 'close', length: 20, offset: 0 })).toBe('SMA 20');
    expect(instanceLabel(SMA, { source: 'hl2', length: 5, offset: 3 })).toBe('SMA 5 hl2 3');
  });
});

describe('indicator values', () => {
  const bars = [
    { time: '2026-11-18', open: 1, high: 1, low: 1, close: 1, volume: 0 },
    { time: '2026-11-19', open: 1, high: 1, low: 1, close: 1, volume: 0 },
    { time: '2026-11-20', open: 1, high: 1, low: 1, close: 1, volume: 0 },
  ];

  it('asks for exactly the loaded bars (epoch seconds, inclusive)', () => {
    const series = { symbol: 'AAPL', interval: '1D', adjusted: true, transform: 'none' } as const;
    expect(computeBody(series, bars, 'sma', { length: 2 })).toEqual({
      ...series,
      id: 'sma',
      params: { length: 2 },
      start: Date.UTC(2026, 10, 18) / 1000,
      end: Date.UTC(2026, 10, 20) / 1000,
    });
    expect(computeBody(series, [], 'sma', {})).toBeNull();
  });

  it('parses a response and places it on the bars by time', () => {
    const data = parseCompute({
      id: 'sma',
      version: 1,
      params: { length: 2 },
      time: ['2026-11-19', '2026-11-20'],
      outputs: { ma: [null, 1.5] },
      warmup: 1,
      lookback: 250,
    });
    expect(alignToBars(bars, data)).toEqual({ ma: [null, null, 1.5] });
  });

  it('reads the offsets and the notes, with none by default', () => {
    const base = { id: 'ichimoku', params: {}, time: [], outputs: {}, warmup: 0 };
    expect(parseCompute(base)).toMatchObject({
      offsets: {},
      note: null,
      benchmarkNote: null,
    });
    const data = parseCompute({
      ...base,
      offsets: { span_a: 25, chikou: -25 },
      note: 'No volume on SPX: MFI reads volume',
      benchmark_note: '1D bars of QQQ could not be loaded',
    });
    expect(data.offsets).toEqual({ span_a: 25, chikou: -25 });
    expect(data.note).toBe('No volume on SPX: MFI reads volume');
    expect(data.benchmarkNote).toBe('1D bars of QQQ could not be loaded');
  });

  it('rejects outputs whose length differs from the times', () => {
    expect(() =>
      parseCompute({ id: 'sma', params: {}, time: ['2026-11-19'], outputs: { ma: [] } }),
    ).toThrow(/output ma/);
  });
});

describe('a text param (the Expression indicators, NT3)', () => {
  const raw = INDICATORS[0] as Record<string, unknown> & { params: Record<string, unknown>[] };
  const [expr] = parseIndicatorList([
    {
      ...raw,
      id: 'expr',
      short_name: 'Expr',
      params: [
        {
          name: 'expression',
          type: 'text',
          default: 'close',
          label: 'Expression',
          min: null,
          max: null,
          step: null,
          options: [],
          option_labels: [],
          requires: null,
        },
      ],
    },
  ]);

  it('is parsed, and the legend shows the first characters of a long text', () => {
    if (expr === undefined) throw new Error('not parsed');
    expect(expr.params[0]?.type).toBe('text');
    expect(instanceLabel(expr, { expression: 'close' })).toBe('Expr');
    expect(instanceLabel(expr, { expression: 'rsi(14)' })).toBe('Expr rsi(14)');
    expect(instanceLabel(expr, { expression: 'sma(20) > sma(50) and rising(sma(20), 5)' })).toBe(
      'Expr sma(20) > sma(50) and r…',
    );
  });
});
