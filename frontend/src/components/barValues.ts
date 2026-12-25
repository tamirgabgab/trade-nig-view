import type { ChartData } from '../store/chartDataStore.ts';
import { format, formatVolume, withUnit } from './formatNumber.ts';
import type { IndicatorView, OutputView } from './useChartIndicators.ts';

/** One value of every bar, as the Data window writes it. */
export interface BarValue {
  label: string;
  color?: string;
  at: (index: number) => number | null;
  text: (value: number | null) => string;
  /** From one bar to another: "+30.00 (+6.00%)"; the percent where the value is a price or a
   *  volume, and above zero. */
  change: (from: number | null, to: number | null) => string;
}

type Write = (value: number, signed?: boolean) => string;

/** `points`: how a difference is written when it is not in the value's own unit. */
function valueOf(
  at: BarValue['at'],
  write: Write,
  ratio: boolean,
  points: Write = write,
): Pick<BarValue, 'at' | 'text' | 'change'> {
  return {
    at,
    text: (value) => (value === null ? '—' : write(value)),
    change: (from, to) => {
      if (from === null || to === null) return '—';
      const by = points(to - from, true);
      return ratio && from > 0
        ? `${by} (${format(to / from - 1, 'fraction', { signed: true })})`
        : by;
    },
  };
}

const price =
  (decimals: number): Write =>
  (value, signed = false) =>
    format(value, 'price', { decimals, signed });
const volume: Write = (value, signed = false) => format(value, 'volume', { signed });
const fraction: Write = (value) => format(value, 'fraction');
/** Between two percentages: points, not percent. */
const points: Write = (value) => `${format(value * 100, 'number', { signed: true })} pp`;

/** The bar's own values: the prices, and the volume where there is one. */
export function barValues(data: ChartData): BarValue[] {
  const field = (key: 'open' | 'high' | 'low' | 'close' | 'volume') => (i: number) =>
    data.bars[i]?.[key] ?? null;
  const prices = (['open', 'high', 'low', 'close'] as const).map((key) => ({
    label: `${key.slice(0, 1).toUpperCase()}${key.slice(1)}`,
    ...valueOf(field(key), price(data.decimals), true),
  }));
  if (!data.hasVolume) return prices;
  const vol = valueOf(field('volume'), volume, true);
  return [
    ...prices,
    {
      label: 'Volume',
      ...vol,
      text: (v) => (v === null ? '—' : withUnit(formatVolume(v), data.volumeUnit)),
    },
  ];
}

/** Markers: a dot (pivots) has its price on the bar it is drawn on; arrows (crosses) hold
 *  direction codes, not prices, and are left out as in the legend. */
const isDot = (output: OutputView) => output.plot === 'markers' && output.style.shape !== undefined;

/** An indicator's values, as the legend writes them. */
export function outputValues(view: IndicatorView, decimals: number): BarValue[] {
  return view.outputs.flatMap((output) => {
    const { style, plot } = output;
    if ((plot === 'markers' && !isDot(output)) || style.display === 'none') return [];
    const at = (i: number) => output.values[i + (isDot(output) ? output.displayShift : 0)] ?? null;
    const volumes = style.format === 'volume' || style.price_scale === 'volume';
    const percents = style.format === 'fraction';
    const value = volumes
      ? valueOf(at, volume, style.price_scale === 'volume')
      : percents
        ? valueOf(at, fraction, false, points)
        : // Over the price it is a price; in a pane of its own (RSI) only the difference means something.
          valueOf(at, price(decimals), view.spec?.overlay === true);
    return [
      {
        label: output.label,
        color: output.color,
        ...value,
        // A background's value is a code (a regime), with nothing between two of them.
        ...(plot === 'background' ? { change: () => '—' } : {}),
      },
    ];
  });
}
