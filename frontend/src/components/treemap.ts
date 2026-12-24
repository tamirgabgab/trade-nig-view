/** A rectangle: its top-left corner and its size, in the box's units. */
export interface Tile {
  x: number;
  y: number;
  w: number;
  h: number;
}

/**
 * A squarified treemap (Bruls, Huizing and van Wijk, 2000): `values` laid out in `box`, each tile's
 * area in proportion to its value, the tiles kept as near square as the greedy rule finds.
 *
 * The values are placed largest first. Along the shorter side of what is left, a row takes the next
 * value while that does not worsen its worst aspect ratio,
 * $\max\left(\frac{s^2 a_{\max}}{A^2}, \frac{A^2}{s^2 a_{\min}}\right)$ for side $s$ and row area
 * $A$; then the row is laid down across that side and the rest of the box follows.
 *
 * Returns one tile per value, in the order given; a value of zero or less (or an empty box) gets an
 * empty tile at the box's corner.
 */
export function squarify(values: readonly number[], box: Tile): Tile[] {
  const out: Tile[] = values.map(() => ({ x: box.x, y: box.y, w: 0, h: 0 }));
  const total = values.reduce((sum, v) => sum + Math.max(v, 0), 0);
  if (total <= 0 || box.w <= 0 || box.h <= 0) return out;
  const scale = (box.w * box.h) / total;
  const order = values
    .map((v, index) => ({ area: Math.max(v, 0) * scale, index }))
    .filter((item) => item.area > 0)
    .sort((a, b) => b.area - a.area || a.index - b.index);

  let { x, y, w, h } = box;
  const worst = (row: readonly { area: number }[], side: number) => {
    const sum = row.reduce((s, r) => s + r.area, 0);
    const max = Math.max(...row.map((r) => r.area));
    const min = Math.min(...row.map((r) => r.area));
    return Math.max((side * side * max) / (sum * sum), (sum * sum) / (side * side * min));
  };
  const lay = (row: readonly { area: number; index: number }[]) => {
    const sum = row.reduce((s, r) => s + r.area, 0);
    if (w >= h) {
      // A column at the left, its tiles stacked down.
      const width = sum / h;
      let at = y;
      for (const r of row) {
        const height = r.area / width;
        out[r.index] = { x, y: at, w: width, h: height };
        at += height;
      }
      x += width;
      w -= width;
    } else {
      // A row along the top, its tiles side by side.
      const height = sum / w;
      let at = x;
      for (const r of row) {
        const width = r.area / height;
        out[r.index] = { x: at, y, w: width, h: height };
        at += width;
      }
      y += height;
      h -= height;
    }
  };

  let row: { area: number; index: number }[] = [];
  for (const item of order) {
    const side = Math.min(w, h);
    if (row.length > 0 && worst([...row, item], side) > worst(row, side)) {
      lay(row);
      row = [];
    }
    row.push(item);
  }
  if (row.length > 0) lay(row);
  return out;
}

const ASIDE: Record<string, readonly [number, number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};

/** The tile an arrow key goes to from tile `from`: of those whose middle is on that side, the
 *  nearest; null: none, or another key. */
export function neighbour(tiles: readonly Tile[], from: number, key: string): number | null {
  const aside = ASIDE[key];
  const at = tiles[from];
  if (aside === undefined || at === undefined) return null;
  const [dx, dy] = aside;
  let best: number | null = null;
  let least = Infinity;
  tiles.forEach((t, i) => {
    const x = t.x + t.w / 2 - (at.x + at.w / 2);
    const y = t.y + t.h / 2 - (at.y + at.h / 2);
    const ahead = x * dx + y * dy;
    // From edge to edge ahead, from middle to middle across.
    const half = Math.abs((dx * (t.w + at.w)) / 2 + (dy * (t.h + at.h)) / 2);
    const away = Math.max(ahead - half, 0) + Math.abs(x * dy + y * dx);
    if (i !== from && ahead > 0.5 && away < least) {
      best = i;
      least = away;
    }
  });
  return best;
}
