import type { CSSProperties } from 'react';

import { floatAt } from './floatAt.ts';

/** The quick look's width, in px. */
const WIDTH = 288;
/** Its height at most: a long note, in the largest text size. */
const TALL = 380;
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
 * Where the quick look opens, always inside the window and never over its own row: beside a table's
 * row (the watchlist, a narrow table) and a map's tall tile, where there is room; else under or over
 * it by the pointer's `x` (null: at its left edge). Only a tile with room on no side has it over it,
 * at the window's edge.
 */
export function placeBy(row: HTMLElement, x: number | null): CSSProperties {
  const { innerWidth, innerHeight } = window;
  const box = row.getBoundingClientRect();
  // The part on the screen: Alt+Q may be of a row that was scrolled away.
  const [top, bottom] = [box.top, box.bottom].map((y) => Math.min(Math.max(y, 0), innerHeight)) as [
    number,
    number,
  ];
  const under = innerHeight - bottom;
  const cramped = Math.max(top, under) <= TALL;
  if (row.matches('tr') || cramped) {
    const before = box.left - WIDTH - GAP;
    const after = box.right + GAP;
    const beside = before >= GAP ? before : after + WIDTH + GAP <= innerWidth ? after : null;
    if (beside !== null) {
      const at =
        top < innerHeight / 2 ? { top: Math.max(top, GAP) } : { bottom: Math.max(under, GAP) };
      return { width: WIDTH, left: beside, ...at };
    }
  }
  const right = x === null ? box.left + WIDTH : x + WIDTH / 2;
  const edge = under > top ? { top: 'auto', bottom: GAP } : { top: GAP, bottom: 'auto' };
  return {
    width: WIDTH,
    ...floatAt({ top, bottom, right }, WIDTH, TALL),
    ...(cramped && edge),
  };
}
