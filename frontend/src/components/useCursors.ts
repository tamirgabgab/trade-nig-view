import { useEffect, useMemo } from 'react';

import type { Bar } from '../api/bars.ts';
import { barHolding, type Period } from '../chart/barsByTime.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { barSeconds } from '../chart/visibleRange.ts';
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

/** The bars from the earlier cursor up to the later one, as a period drawn from the later one. */
export function cursorPeriod({
  A,
  B,
}: Record<CursorName, Bar['time'] | null>): { label: string; period: Period } | null {
  if (A === null || B === null || A === B) return null;
  const forward = barSeconds(A) < barSeconds(B);
  return {
    label: forward ? 'A over B' : 'B over A',
    period: { start: forward ? A : B, end: null, over: forward ? B : A },
  };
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
        const index = at[name];
        return index === null ? [] : [{ name, index }];
      }),
      (name, index) => {
        const bar = bars[index];
        if (bar !== undefined) useCursorStore.getState().place(name, bar.time);
      },
    );
  }, [engine, at, bars]);
  return at;
}
