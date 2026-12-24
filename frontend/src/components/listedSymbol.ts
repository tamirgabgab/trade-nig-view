import type { CSSProperties } from 'react';

import { floatAt } from './floatAt.ts';

/** The quick look's width, in px. */
const WIDTH = 288;
/** About its height with a long note. */
const TALL = 320;
const GAP = 8;

/** A symbol as a list shows it: its mark (its button, or a watchlist's row) and its row. */
export interface Listed {
  symbol: string;
  mark: HTMLElement;
  row: HTMLElement;
}

/**
 * The symbol `at` stands for (QW6): that of the mark it is in (`data-symbol-menu`, or the
 * watchlist's own `data-symbol`), or of its table row when the row marks one symbol alone.
 */
export function listedAt(at: Element | null): Listed | null {
  const row = at?.closest('tr') ?? null;
  const own = at?.closest<HTMLElement>('[data-symbol-menu], tr[data-symbol]');
  const marks = row?.querySelectorAll<HTMLElement>('[data-symbol-menu]') ?? [];
  const mark = own ?? (marks.length === 1 ? marks[0] : null);
  const symbol = mark?.dataset.symbolMenu ?? mark?.dataset.symbol;
  return mark == null || symbol === undefined ? null : { symbol, mark, row: row ?? mark };
}

/**
 * Where the quick look opens, never over its own row: beside a table's row (the watchlist, a narrow
 * table) and a map's tall tile, where there is room; else under or over it by the pointer's `x`
 * (null: at its left edge).
 */
export function placeBy(row: HTMLElement, x: number | null): CSSProperties {
  const { left, top, right, bottom } = row.getBoundingClientRect();
  const { innerWidth, innerHeight } = window;
  if (row.matches('tr') || Math.max(top, innerHeight - bottom) < TALL) {
    const before = left - WIDTH - GAP;
    const after = right + GAP;
    const beside = before >= GAP ? before : after + WIDTH + GAP <= innerWidth ? after : null;
    if (beside !== null) {
      const high = top < innerHeight / 2;
      return { width: WIDTH, left: beside, ...(high ? { top } : { bottom: innerHeight - bottom }) };
    }
  }
  const at = { top, bottom, right: x === null ? left + WIDTH : x + WIDTH / 2 };
  return { width: WIDTH, ...floatAt(at, WIDTH, innerHeight / 2) };
}
