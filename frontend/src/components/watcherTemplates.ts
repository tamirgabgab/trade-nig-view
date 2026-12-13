import type { Ref, Row } from './ruleDraft.ts';
import type { Group } from '../screener/screenDraft.ts';

/**
 * The watchers' templates (NT2, ADR 0165), on daily bars: each is LP9's groups, edited like any
 * other once picked. A watcher fires when its rule turns true, so each names the day it starts.
 */

type Params = Record<string, number | boolean | string>;
const ind = (id: string, params: Params, output: string, ago = 0): Ref => ({
  kind: 'indicator',
  id,
  params,
  output,
  interval: null,
  ...(ago > 0 ? { ago } : {}),
});
const value = (v: number): Ref => ({ kind: 'value', value: v });
const and = (rows: Row[]): Group[] => [{ op: 'and', rows }];

/** Bars back a moving average must be below today's to count as rising. */
const RISING = 5;

function linedUp(id: 'sma' | 'ema'): Group[] {
  const ma = (length: number, ago = 0) => ind(id, { length }, 'ma', ago);
  return and([
    { left: ma(20), op: 'gt', right: ma(50) },
    { left: ma(50), op: 'gt', right: ma(200) },
    ...[20, 50, 200].map((n): Row => ({ left: ma(n), op: 'gt', right: ma(n, RISING) })),
  ]);
}

export interface WatcherTemplate {
  id: string;
  label: string;
  groups: () => Group[];
}

export const WATCHER_TEMPLATES: readonly WatcherTemplate[] = [
  {
    id: 'sma_lined_up',
    label: 'Moving averages lined up (SMA 20 > 50 > 200, each rising)',
    groups: () => linedUp('sma'),
  },
  {
    id: 'ema_lined_up',
    label: 'Moving averages lined up (EMA 20 > 50 > 200, each rising)',
    groups: () => linedUp('ema'),
  },
  {
    id: 'golden_cross',
    label: 'Golden cross (SMA 50 crosses above SMA 200)',
    groups: () =>
      and([
        {
          left: ind('sma', { length: 50 }, 'ma'),
          op: 'crosses_above',
          right: ind('sma', { length: 200 }, 'ma'),
        },
      ]),
  },
  {
    id: 'high_52w',
    label: 'New 52-week high on heavy volume (RVOL 20 > 2)',
    // The bar's high (a 1-bar channel's top) above the 252 bars' top before it.
    groups: () =>
      and([
        {
          left: ind('donchian', { length: 1 }, 'upper'),
          op: 'gt',
          right: ind('donchian', { length: 252 }, 'upper', 1),
        },
        { left: ind('rvol', { length: 20 }, 'rvol'), op: 'gt', right: value(2) },
      ]),
  },
  {
    id: 'squeeze_release',
    label: 'Keltner squeeze releasing (Bollinger 20 × 2 leave Keltner 20 × 1.5)',
    groups: () =>
      and([
        {
          left: ind('keltner', { mult: 1.5 }, 'squeeze'),
          op: 'crosses_below', // from 1 (in the squeeze) to 0
          right: value(1),
        },
      ]),
  },
];
