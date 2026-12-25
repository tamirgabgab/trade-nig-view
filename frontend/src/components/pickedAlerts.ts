import type { AlertBody } from '../api/alerts.ts';
import type { Interval } from '../api/bars.ts';
import { instanceLabel, type IndicatorInfo } from '../api/indicators.ts';
import type { Quote } from '../api/market.ts';
import { moveTitle, OPS, priceTitle, type MoveWay, type Op } from './alertChanges.ts';
import { atTick } from './formatNumber.ts';
import { numbering, type Ref } from './ruleDraft.ts';
import { symbolName } from './symbolName.ts';

/** The alert that each symbol picked in a list gets (WV3, ADR 0261). */
export type EachAlert =
  /** A move from yesterday's close, in %. */
  | { kind: 'move'; way: MoveWay; pct: string }
  /** A level so many % from each symbol's price now. */
  | { kind: 'distance'; way: 'up' | 'down'; pct: string }
  /** One condition on each closed bar of `interval`. */
  | { kind: 'condition'; left: Ref; op: Op; right: Ref; interval: Interval };

export type Trigger = 'once' | 'every';

/** One symbol's line: its alert, or why it gets none; a distance's price and level. */
export interface PickedAlert {
  symbol: string;
  price?: number;
  level?: number;
  body: AlertBody | null;
  why?: string;
}

/** A side of a condition in words: "RSI 14", "MACD 12 26 9 · Signal (1W)", "close", "30". */
function sideWords(ref: Ref, indicators: readonly IndicatorInfo[]): string {
  const ago = 'ago' in ref && (ref.ago ?? 0) > 0 ? `[${String(ref.ago)}]` : '';
  if (ref.kind === 'price') return ref.price + ago;
  if (ref.kind === 'value') return String(ref.value);
  if (ref.kind !== 'indicator') return '';
  const spec = indicators.find((i) => i.id === ref.id);
  if (spec === undefined) return ref.id + ago;
  const outputs = spec.outputs.filter((o) => o.readable);
  const output = outputs.length > 1 ? outputs.find((o) => o.name === ref.output)?.label : undefined;
  return [
    instanceLabel(spec, ref.params),
    ...(output === undefined ? [] : [`· ${output}`]),
    ...(ref.interval === null ? [] : [`(${ref.interval})`]),
  ]
    .join(' ')
    .concat(ago);
}

/** `each` for every one of `symbols`; a distance needs their `quotes` and ticks (`decimals`). */
export function pickedAlerts(
  symbols: readonly string[],
  each: EachAlert,
  trigger: Trigger,
  indicators: readonly IndicatorInfo[],
  quoteOf: (symbol: string) => Quote | undefined,
  decimalsOf: (symbol: string) => number,
): PickedAlert[] {
  return symbols.map((symbol): PickedAlert => {
    const base = { symbol, trigger, active: true };
    if (each.kind === 'move') {
      const { way, pct } = each;
      return {
        symbol,
        body: {
          ...base,
          title: moveTitle(symbol, way, pct),
          rule: { kind: 'move', pct: Number(pct), direction: way },
        },
      };
    }
    if (each.kind === 'condition') {
      const { indicators: used, operand } = numbering();
      const condition = { left: operand(each.left), op: each.op, right: operand(each.right) };
      const words = [
        sideWords(each.left, indicators),
        OPS.find((o) => o.id === each.op)?.label.toLowerCase(),
        sideWords(each.right, indicators),
      ].join(' ');
      return {
        symbol,
        body: {
          ...base,
          title: `${symbolName(symbol)} ${each.interval}: ${words}`.slice(0, 160),
          rule: {
            kind: 'indicator',
            interval: each.interval,
            adjusted: true,
            transform: 'none',
            extended: false,
            indicators: used,
            condition,
          },
        },
      };
    }
    const quote = quoteOf(symbol);
    const price = quote?.last ?? null;
    if (price === null) {
      const why = quote === undefined || quote.pending ? 'its price is loading' : 'it has no price';
      return { symbol, body: null, why };
    }
    if (price <= 0) return { symbol, price, body: null, why: 'its price is not above 0' };
    const up = each.way === 'up';
    const decimals = decimalsOf(symbol);
    const level = atTick(price * (1 + ((up ? 1 : -1) * Number(each.pct)) / 100), decimals);
    if (level <= 0) return { symbol, price, body: null, why: 'its level is not above 0' };
    if (level === atTick(price, decimals))
      return { symbol, price, body: null, why: `${each.pct}% is less than its tick` };
    const direction = up ? 'crossing_up' : 'crossing_down';
    return {
      symbol,
      price,
      level,
      body: {
        ...base,
        title: priceTitle(symbol, direction, String(level)),
        rule: { kind: 'price', direction, level },
      },
    };
  });
}
