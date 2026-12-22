/**
 * Where a schematic's blocks and wires go (LK12, ADR 0233), from left to right as a circuit is
 * drawn: a pure function of the blocks, so it is tested without a page.
 *
 * - **Columns:** a block stands one column left of the farthest reader of its value (the longest way
 *   to the output). A wire that passes a column has a place of its own in it, as a block has.
 * - **Order:** in a column as the rule is written, then by the middle of what each is wired to,
 *   while that crosses fewer wires.
 * - **Heights:** each beside the pin it feeds, as near as the ones around it let it (the least
 *   squares under the gaps, by pooling neighbours). An output that is level with a pin of another
 *   wire moves a few px off it: two wires never share a stretch of line.
 * - **Tracks:** between two columns every wire that turns has a vertical line; two that overlap
 *   stand on tracks of their own, in the order that crosses less.
 *
 * All sizes are px at a text size of 100 %, times `unit`.
 */
import type { Block } from '../api/schematic.ts';

export type Shape = 'and' | 'or' | 'xor' | 'not' | 'box';

export interface PinAt {
  x: number;
  y: number;
  /** A value written in the rule, on the pin itself (null: a wire comes in). */
  text: string | null;
  role: string | null;
  block: number | null;
  /** Its place among the block's pins. */
  pin: number;
}

/** Nothing comes in and nothing is written: a draft's empty pin. */
export const isEmpty = (p: { block?: number | null; text?: string | null }) =>
  p.block == null && p.text == null;

export interface Box {
  id: number;
  shape: Shape;
  column: number;
  x: number;
  y: number;
  w: number;
  h: number;
  label: string;
  pins: readonly PinAt[];
  out: { x: number; y: number };
  folded: boolean;
  /** The parts that are drawn nowhere else while it is folded. */
  hidden: number;
}

export type Line = readonly [x0: number, y0: number, x1: number, y1: number];

export interface Net {
  /** The block whose value it carries. */
  block: number;
  lines: readonly Line[];
  /** Where it splits. */
  dots: readonly (readonly [number, number])[];
}

export interface Drawing {
  width: number;
  height: number;
  boxes: readonly Box[];
  nets: readonly Net[];
}

/** The most blocks a schematic starts with. */
export const MOST = 30;
/** The longest label: the whole text is under the drawing. */
export const LABEL = 26;

/** A monospace character of `--text-small`, a row of text, a pin's row. */
const CHAR = 7.3;
const TEXT = 16;
const PIN = 18;
const GATE = 46;
const GAP = 20;
const NEAR = 8;
const TRACK = 9;
/** The room right of a block: its value, 1 or 0, over the wire. */
const VALUE = 16;
const OUT = 34;
/** Two lines this near are one to the eye. */
const APART = 3;
const NUDGE = 6;
const SWEEPS = 6;

const GATES: Readonly<Record<string, Shape>> = { and: 'and', or: 'or', xor: 'xor', not: 'not' };

const inputs = (b: Block) => b.pins.flatMap((p) => (p.block == null ? [] : [p.block]));

/** Whether a block has parts that fold into it. */
export const folds = (b: Block) => b.pins.some((p) => p.block != null);

/** The blocks that are drawn: those the output reaches without passing a folded one. */
export function reached(
  blocks: readonly Block[],
  root: number,
  folded: (id: number) => boolean,
): Set<number> {
  const seen = new Set([root]);
  for (const id of seen) {
    const b = blocks[id];
    if (b !== undefined && !folded(id)) for (const at of inputs(b)) seen.add(at);
  }
  return seen;
}

/** The blocks folded at first: a saved expression, and in a large rule its deep parts, but for
 *  those that have an empty pin. */
export function startsFolded(blocks: readonly Block[], root: number): Set<number> {
  const waits = (id: number) =>
    [...reached(blocks, id, () => false)].some((at) =>
      blocks[at]?.pins.some((p) => p.read && isEmpty(p)),
    );
  const folded = new Set(
    blocks.flatMap((b, id) => (b.op.startsWith('$') && id !== root ? [id] : [])),
  );
  let level = [root];
  const seen = new Set(level);
  while (level.length > 0) {
    const next = new Set<number>();
    for (const id of level) {
      const b = blocks[id];
      if (b === undefined || folded.has(id)) continue;
      for (const at of inputs(b)) if (!seen.has(at)) next.add(at);
    }
    if (seen.size + next.size > MOST && !level.includes(root)) {
      for (const id of level) {
        const b = blocks[id];
        if (b !== undefined && inputs(b).some((at) => next.has(at)) && !waits(id)) folded.add(id);
      }
      break;
    }
    for (const at of next) seen.add(at);
    level = [...next];
  }
  return folded;
}

export const cut = (text: string, most = LABEL) =>
  text.length <= most ? text : `${text.slice(0, most - 1)}…`;

/** `wanted` moved the least (in squares) so that each is `apart[i]` or more after the one before
 *  it: pooling neighbours that would overlap. */
export function spread(wanted: readonly number[], apart: readonly number[]): number[] {
  const shift: number[] = [];
  let total = 0;
  for (let i = 0; i < wanted.length; i += 1) shift.push((total += i === 0 ? 0 : (apart[i] ?? 0)));
  const pools: { sum: number; n: number }[] = [];
  wanted.forEach((y, i) => {
    let pool = { sum: y - (shift[i] ?? 0), n: 1 };
    for (let last = pools.at(-1); last !== undefined; last = pools.at(-1)) {
      if (last.sum / last.n < pool.sum / pool.n) break;
      pools.pop();
      pool = { sum: pool.sum + last.sum, n: pool.n + last.n };
    }
    pools.push(pool);
  });
  return pools
    .flatMap((p) => Array.from({ length: p.n }, () => p.sum / p.n))
    .map((y, i) => y + (shift[i] ?? 0));
}

/** A block, or a wire passing its column, in the column's order. */
interface Item {
  /** The block, or the one whose value passes. */
  id: number;
  passes: boolean;
  y: number;
  h: number;
  out: number;
}

/** A block's size and pins, at its own origin. */
interface Size {
  shape: Shape;
  w: number;
  h: number;
  out: number;
  /** The constants' room on its left, and the value's on its right. */
  left: number;
  right: number;
  label: string;
  pins: Omit<PinAt, 'x'>[];
}

function sizeOf(b: Block, isFolded: boolean, isRoot: boolean): Size {
  const shape = (isFolded ? undefined : GATES[b.op]) ?? 'box';
  const pins = isFolded ? [] : b.pins.map((p, pin) => ({ ...p, pin })).filter((p) => p.read);
  const label = cut(isFolded ? b.text : b.label);
  const right = isRoot ? OUT : b.kind == null ? VALUE : 4;
  const texts = pins.map((p) => (p.text == null || p.block != null ? null : cut(p.text, 14)));
  const left = Math.max(isFolded ? 4 * CHAR : 0, ...texts.map((t) => (t?.length ?? 0) * CHAR)) + 6;
  const placed = (y: (i: number) => number) =>
    pins.map((p, i) => ({
      y: y(i),
      text: texts[i] ?? null,
      role: p.role ?? null,
      block: p.block ?? null,
      pin: p.pin,
    }));
  if (shape !== 'box') {
    const h = Math.max(2 * PIN, pins.length * PIN);
    const row = h / pins.length;
    return {
      shape,
      w: GATE,
      h,
      out: h / 2,
      left,
      right,
      label,
      pins: placed((i) => (i + 0.5) * row),
    };
  }
  const head = TEXT * (b.kind == null ? 1 : 2);
  const role = Math.max(0, ...pins.map((p) => p.role?.length ?? 0)) * CHAR;
  const w = Math.max(label.length * CHAR + 16, b.kind == null ? 28 : 78, role + 24);
  if (role > 0) {
    const h = head + 8 + pins.length * PIN;
    const first = head + 4 + PIN / 2;
    return { shape, w, h, out: first, left, right, label, pins: placed((i) => first + i * PIN) };
  }
  const h = Math.max(head + 8, pins.length * PIN, 2 * PIN * (b.kind == null ? 1 : 0));
  const row = h / Math.max(pins.length, 1);
  return { shape, w, h, out: h / 2, left, right, label, pins: placed((i) => (i + 0.5) * row) };
}

/** Where a net goes from one column to the next one on its right. */
interface Channel {
  id: number;
  from: number;
  to: number[];
}

/** How many times two wires cross between a column and the next, by their places in both. */
function crossings(pairs: readonly (readonly [number, number])[]): number {
  let n = 0;
  pairs.forEach(([a, b], i) => {
    for (const [c, d] of pairs.slice(0, i)) if ((a - c) * (b - d) < 0) n += 1;
  });
  return n;
}

/** How many crossings `a`'s vertical line left of `b`'s makes. */
function cost(a: Channel, b: Channel): number {
  const inside = (y: number, c: Channel) =>
    y > Math.min(c.from, ...c.to) && y < Math.max(c.from, ...c.to);
  // `a`'s lines to its pins cross `b`'s vertical, and `b`'s from its block cross `a`'s.
  return a.to.filter((y) => inside(y, b)).length + (inside(b.from, a) ? 1 : 0);
}

const turns = (c: Channel) => c.to.some((y) => y !== c.from);
const top = (c: Channel) => Math.min(c.from, ...c.to);
const bottom = (c: Channel) => Math.max(c.from, ...c.to);

/** Each turning wire's track, from the left, and how many there are. */
function tracks(channels: readonly Channel[]): { at: Map<number, number>; n: number } {
  const order: Channel[] = [];
  for (const c of channels.filter(turns)) {
    // Its place in the order that crosses the least with those already in it.
    let here = order.reduce((sum, other) => sum + cost(c, other), 0);
    let best = { at: 0, cost: here };
    order.forEach((other, i) => {
      here += cost(other, c) - cost(c, other);
      if (here < best.cost) best = { at: i + 1, cost: here };
    });
    order.splice(best.at, 0, c);
  }
  const at = new Map<number, number>();
  order.forEach((c, i) => {
    const before = order
      .slice(0, i)
      .filter((o) => top(o) <= bottom(c) + APART && bottom(o) >= top(c) - APART)
      .map((o) => (at.get(o.id) ?? 0) + 1);
    at.set(c.id, Math.max(0, ...before));
  });
  return { at, n: Math.max(0, ...[...at.values()].map((t) => t + 1)) };
}

/** The drawing of `root`, and under it each loose part of a draft (LK13), with their outputs on one
 *  side. */
export function layOutAll(
  blocks: readonly Block[],
  root: number,
  loose: readonly number[],
  folded: (id: number) => boolean,
  unit = 1,
): Drawing {
  const parts = [root, ...loose].map((at) => layOut(blocks, at, folded, unit));
  const width = Math.max(...parts.map((d) => d.width));
  let height = 0;
  const moved = parts.map((d) => {
    const [dx, dy] = [width - d.width, height];
    height += d.height;
    const at = <T extends { x: number; y: number }>(p: T) => ({ ...p, x: p.x + dx, y: p.y + dy });
    return {
      boxes: d.boxes.map((b) => ({ ...at(b), pins: b.pins.map(at), out: at(b.out) })),
      nets: d.nets.map((n) => ({
        ...n,
        lines: n.lines.map(([a, b, c, e]): Line => [a + dx, b + dy, c + dx, e + dy]),
        dots: n.dots.map(([a, b]): [number, number] => [a + dx, b + dy]),
      })),
    };
  });
  return {
    width,
    height,
    boxes: moved.flatMap((d) => d.boxes),
    nets: moved.flatMap((d) => d.nets),
  };
}

export function layOut(
  blocks: readonly Block[],
  root: number,
  folded: (id: number) => boolean,
  unit = 1,
): Drawing {
  const ids = [...reached(blocks, root, folded)].sort((a, b) => b - a);
  const shut = (id: number) => {
    const b = blocks[id];
    return b !== undefined && folds(b) && folded(id);
  };
  const sizes = new Map<number, Size>();
  // Readers come after what they read, so downwards every reader has its column already.
  const column = new Map(ids.map((id) => [id, 0]));
  for (const id of ids) {
    const b = blocks[id];
    if (b === undefined) continue;
    const size = sizeOf(b, shut(id), id === root);
    sizes.set(id, size);
    for (const p of size.pins)
      if (p.block !== null)
        column.set(p.block, Math.max(column.get(p.block) ?? 0, (column.get(id) ?? 0) + 1));
  }
  const pinsOf = (id: number) => sizes.get(id)?.pins ?? [];
  const at = (id: number) => column.get(id) ?? 0;

  // The columns, from the output leftwards, each in the order the rule is written.
  const columns: Item[][] = Array.from({ length: Math.max(0, ...column.values()) + 1 }, () => []);
  const find = (k: number, id: number) => columns[k]?.find((i) => i.id === id);
  const visit = (id: number) => {
    const size = sizes.get(id);
    if (size === undefined) return;
    columns[at(id)]?.push({ id, passes: false, y: 0, h: size.h, out: size.out });
    for (const p of size.pins) {
      if (p.block === null) continue;
      for (let k = at(id) + 1; k < at(p.block); k += 1)
        if (find(k, p.block) === undefined)
          columns[k]?.push({ id: p.block, passes: true, y: 0, h: 0, out: 0 });
      if (find(at(p.block), p.block) === undefined) visit(p.block);
    }
  };
  visit(root);

  /** Where `id`'s wire goes in column `k`: its readers' pins and its own passage. */
  const targets = (k: number, id: number, y: (item: Item, pin: number) => number): number[] =>
    (columns[k] ?? []).flatMap((item) =>
      item.passes
        ? item.id === id
          ? [y(item, 0)]
          : []
        : pinsOf(item.id).flatMap((p, i) => (p.block === id ? [y(item, i)] : [])),
    );
  const places = (k: number) => {
    const place = new Map((columns[k] ?? []).map((item, i) => [item, i]));
    return (item: Item, pin: number) =>
      (place.get(item) ?? 0) + (item.passes ? 0 : (pin + 0.5) / pinsOf(item.id).length);
  };
  const crossed = () => {
    let n = 0;
    for (let k = 1; k < columns.length; k += 1) {
      const to = places(k - 1);
      n += crossings(
        (columns[k] ?? []).flatMap((item, i) =>
          targets(k - 1, item.id, to).map((t): [number, number] => [i, t]),
        ),
      );
    }
    return n;
  };
  const mean = (ys: readonly number[]) => ys.reduce((a, b) => a + b, 0) / ys.length;
  let best = { n: crossed(), columns: columns.map((c) => [...c]) };
  for (let sweep = 0; sweep < SWEEPS && best.n > 0; sweep += 1) {
    const order = columns.map((_, k) => k);
    const leftwards = sweep % 2 === 0;
    for (const k of leftwards ? order.slice(1) : order.reverse().slice(1)) {
      const beside = places(leftwards ? k - 1 : k + 1);
      const key = new Map(
        (columns[k] ?? []).map((item, i) => {
          const wired = leftwards
            ? targets(k - 1, item.id, beside)
            : (item.passes ? [item.id] : pinsOf(item.id).map((p) => p.block)).flatMap((id) => {
                const from = id === null ? undefined : find(k + 1, id);
                return from === undefined ? [] : [beside(from, 0)];
              });
          return [item, wired.length === 0 ? i : mean(wired)];
        }),
      );
      columns[k]?.sort((a, b) => (key.get(a) ?? 0) - (key.get(b) ?? 0));
    }
    const n = crossed();
    if (n < best.n) best = { n, columns: columns.map((c) => [...c]) };
  }
  best.columns.forEach((c, k) => {
    columns[k] = c;
  });

  // The heights, from the output leftwards; then the outputs off the other wires' pins.
  const pinY = (item: Item, pin: number) =>
    item.y + (item.passes ? 0 : (pinsOf(item.id)[pin]?.y ?? 0));
  const channels: Channel[][] = [[]];
  for (let k = 1; k < columns.length; k += 1) {
    const items = columns[k] ?? [];
    const to = items.map((item) => targets(k - 1, item.id, pinY));
    const wanted = items.map((item, i) => mean(to[i] ?? []) - item.out);
    const ys = spread(
      wanted,
      items.map((_, i) => (items[i - 1]?.h ?? 0) + GAP),
    );
    items.forEach((item, i) => {
      const y = Math.round(ys[i] ?? 0);
      const others = to.flatMap((t, j) => (j === i ? [] : t));
      const before = items[i - 1];
      const least = before === undefined ? -Infinity : before.y + before.h + NEAR;
      const most = (ys[i + 1] ?? Infinity) - item.h - NEAR;
      let moved = y;
      for (let d = 0; d <= 2 * NUDGE; d += 1) {
        const tried = y + (d % 2 === 0 ? d / 2 : -(d + 1) / 2);
        const clear = others.every((t) => Math.abs(t - tried - item.out) >= APART);
        if (clear && tried >= least && tried <= most) {
          moved = tried;
          break;
        }
      }
      item.y = moved;
    });
    channels.push(
      items.map((item, i) => ({ id: item.id, from: item.y + item.out, to: to[i] ?? [] })),
    );
  }

  // The widths, from the left: a column's blocks end at its right edge.
  const boxes: Box[] = [];
  const lines = new Map<number, Line[]>();
  const dots = new Map<number, [number, number][]>();
  const add = <T>(map: Map<number, T[]>, id: number, ...more: T[]) => {
    map.set(id, [...(map.get(id) ?? []), ...more]);
  };
  const outX = new Map<number, number>();
  let x = 0;
  for (let k = columns.length - 1; k >= 0; k -= 1) {
    const items = columns[k] ?? [];
    const own = items.flatMap((item) => (item.passes ? [] : [sizes.get(item.id)]));
    const wide = Math.max(12, ...own.map((s) => (s === undefined ? 0 : s.left + s.w + s.right)));
    const coming = channels[k + 1] ?? [];
    const { at: track, n } = tracks(coming);
    const start = k === columns.length - 1 ? 0 : x + (n + 1) * TRACK;
    const end = start + wide;
    const pinX = new Map<number, number>();
    for (const item of items) {
      const size = sizes.get(item.id);
      if (item.passes || size === undefined) continue;
      const left = end - size.right - size.w;
      pinX.set(item.id, left);
      outX.set(item.id, end - size.right);
      boxes.push({
        id: item.id,
        shape: size.shape,
        column: k,
        x: left,
        y: item.y,
        w: size.w,
        h: size.h,
        label: size.label,
        pins: size.pins.map((p) => ({ ...p, x: left, y: item.y + p.y })),
        out: { x: end - size.right, y: item.y + size.out },
        folded: shut(item.id),
        hidden: 0,
      });
    }
    for (const c of coming) {
      // From its block, or from where it left the column before; to the pins, or across this one.
      const from = outX.get(c.id) ?? x;
      const ends = targets(k, c.id, pinY).map((y): [number, number] => {
        const item = items.find(
          (i) =>
            (i.passes && i.id === c.id && i.y === y) ||
            (!i.passes && pinsOf(i.id).some((p, j) => p.block === c.id && pinY(i, j) === y)),
        );
        return [item === undefined || item.passes ? end : (pinX.get(item.id) ?? end), y];
      });
      if (!turns(c)) {
        add(lines, c.id, [from, c.from, Math.max(...ends.map(([to]) => to)), c.from]);
      } else {
        const tx = x + ((track.get(c.id) ?? 0) + 1) * TRACK;
        add<Line>(lines, c.id, [from, c.from, tx, c.from], [tx, top(c), tx, bottom(c)]);
        add<Line>(lines, c.id, ...ends.map(([to, y]): Line => [tx, y, to, y]));
        for (const y of new Set([c.from, ...c.to])) {
          const arms =
            Number(y > top(c)) +
            Number(y < bottom(c)) +
            Number(y === c.from) +
            Number(c.to.includes(y));
          if (arms > 2) add(dots, c.id, [tx, y]);
        }
      }
      outX.set(c.id, end);
    }
    x = end;
  }

  const reachable = new Set(ids);
  const highest = Math.min(
    ...boxes.map((b) => b.y),
    ...[...lines.values()].flat().map((l) => l[1]),
  );
  const lowest = Math.max(
    ...boxes.map((b) => b.y + b.h),
    ...[...lines.values()].flat().map((l) => l[3]),
  );
  const px = (v: number) => v * unit;
  const py = (v: number) => (v - highest + TEXT) * unit;
  return {
    width: px(x),
    height: py(lowest + TEXT),
    boxes: boxes.map((b) => {
      const parts = b.folded ? reached(blocks, b.id, () => false) : new Set<number>();
      return {
        ...b,
        x: px(b.x),
        y: py(b.y),
        w: px(b.w),
        h: px(b.h),
        pins: b.pins.map((p) => ({ ...p, x: px(p.x), y: py(p.y) })),
        out: { x: px(b.out.x), y: py(b.out.y) },
        hidden: [...parts].filter((id) => !reachable.has(id)).length,
      };
    }),
    nets: [...lines].map(([block, own]) => ({
      block,
      lines: own.map(([a, b, c, d]): Line => [px(a), py(b), px(c), py(d)]),
      dots: (dots.get(block) ?? []).map(([a, b]): [number, number] => [px(a), py(b)]),
    })),
  };
}
