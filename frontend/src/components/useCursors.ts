import { useEffect, useMemo } from 'react';

import type { Bar } from '../api/bars.ts';
import { barHolding, type Period } from '../chart/barsByTime.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useCursorStore, type CursorName } from '../store/cursorStore.ts';
import { useUiStore } from '../store/uiStore.ts';

export const CURSORS: readonly CursorName[] = ['A', 'B'];

/** The bar each cursor stands on; null: not placed, or its time is outside the bars shown. */
export type CursorBars = Record<CursorName, number | null>;

/** Place a cursor and open the table of its values, where the panel is not open already. */
export function placeCursor(name: CursorName, time: Bar['time']): void {
  useCursorStore.getState().place(name, time);
  useUiStore.getState().openSidebar('data');
}

/** Place both on the bars on screen, a quarter in from each side. */
export function placeCursors(): void {
  const data = useChartDataStore.getState().data;
  const last = (data?.bars.length ?? 0) - 1;
  if (data === null || last < 0) return;
  const { from, to } = data.visible?.() ?? { from: 0, to: last };
  const on = (share: number) => {
    const [first, end] = [Math.max(0, from), Math.min(last, to)];
    return data.bars[Math.min(last, Math.max(0, Math.round(first + share * (end - first))))];
  };
  for (const [name, bar] of [['A', on(0.25)] as const, ['B', on(0.75)] as const]) {
    if (bar !== undefined) placeCursor(name, bar.time);
  }
}

/** From the bar the earlier cursor stands on up to the later one's, as a period drawn from there:
 *  the bars' own times, as a cursor's may be a closed day or another interval's. */
export function cursorPeriod(
  bars: readonly Bar[],
  { A, B }: CursorBars,
): { label: string; period: Period } | null {
  if (A === null || B === null || A === B) return null;
  const [start, over] = [bars[Math.min(A, B)]?.time, bars[Math.max(A, B)]?.time];
  if (start === undefined || over === undefined) return null;
  return { label: A < B ? 'A over B' : 'B over A', period: { start, end: null, over } };
}

/**
 * The cursors A and B (WV2) on this chart's bars, drawn on `engine`; one dragged there moves on
 * every chart. `length` is a bar's in seconds and `zone` the exchange's.
 */
export function useCursors(
  engine: ChartEngine | null,
  bars: readonly Bar[],
  length: number,
  zone: string,
): CursorBars {
  const a = useCursorStore((s) => s.A);
  const b = useCursorStore((s) => s.B);
  const at = useMemo(() => {
    const on = (time: Bar['time'] | null) =>
      time === null ? null : barHolding(bars, time, length, zone);
    return { A: on(a), B: on(b) };
  }, [a, b, bars, length, zone]);
  useEffect(() => {
    engine?.cursors.set(
      CURSORS.flatMap((name) => {
        const [index, time] = [at[name], name === 'A' ? a : b];
        return index === null || time === null ? [] : [{ name, index, time }];
      }),
      useCursorStore.getState().place,
    );
  }, [engine, at, a, b]);
  return at;
}
