/**
 * Where a state machine's lines and arrows go (LK15, ADR 0243): its states one under another, each a
 * box with a line for every row, and the arrows in a gutter on their right. A pure function of the
 * machine: no line is as high as its text, so nothing moves with what is shown in it.
 *
 * The rows that lead to one state share one arrow into its name (the time limits one of their own,
 * dashed). Two arrows whose ways overlap stand on tracks of their own, the short ones nearest to
 * the boxes.
 *
 * All sizes are px at a text size of 100 %, times `unit`.
 */
import { IDLE, type MachineDraft, MOST, type Target } from './machineDraft.ts';

/** A line's height, a box's border and what is over and under its lines, and between two boxes. */
export const LINE = 22;
export const PAD = 4;
export const GAP = 10;
/** An arrow's head, and the tracks: how far apart, and the widest that all of them may be. */
export const HEAD = 6;
const TRACK = 9;
const TRACKS_MOST = 90;

/**
 * A part of the drawing, by its place: a state `2` (0: Idle), its first row `2 0`, its time limit
 * `2 limit`, the first value it remembers `2 @0`, the line that adds a row `2 add`; the `cancel`
 * and its condition `cancel when`.
 */
export type Part = string;
export const CANCEL: Part = 'cancel';
export const partOf = (state: number | string, line: number | string): Part =>
  `${String(state)} ${String(line)}`;
/** The state (or the cancel) a part is of. */
export const ownerOf = (part: Part): string => part.split(' ')[0] ?? '';

/** The lines of each box, from the top: Idle, the states, then the cancel when there is one. An
 *  `edited` machine has a line that adds a row to each state, and always a cancel. */
export function boxesOf(draft: MachineDraft, edited: boolean): Part[][] {
  const rows = (id: number, moves: readonly unknown[], more: readonly Part[] = []) => [
    ...moves.map((_, i) => partOf(id, i)),
    ...more,
    ...(edited && moves.length < MOST.moves ? [partOf(id, 'add')] : []),
  ];
  return [
    [String(IDLE), ...rows(IDLE, draft.start)],
    ...draft.states.map((s) => [
      String(s.id),
      ...s.remember.map((_, i) => partOf(s.id, `@${String(i)}`)),
      ...rows(s.id, s.moves, [partOf(s.id, 'limit')]),
    ]),
    ...(edited || draft.cancel.trim() !== '' ? [[CANCEL, partOf(CANCEL, 'when')]] : []),
  ];
}

/** The rows that lead to one state, or the time limits that do. */
export interface Net {
  to: number;
  limit: boolean;
  /** Its lines, and the point its head stands on (x is 0: the boxes' edge). */
  d: string;
  y: number;
}

export interface MachineLayout {
  boxes: Part[][];
  nets: readonly Net[];
  /** A row's own way to its state. */
  ways: ReadonlyMap<Part, string>;
  /** Where a part's line is, its middle. */
  middles: ReadonlyMap<Part, number>;
  /** How wide the arrows are. */
  gutter: number;
}

export function layOut(draft: MachineDraft, unit: number, edited = false): MachineLayout {
  const boxes = boxesOf(draft, edited);
  const middles = new Map<Part, number>();
  let top = 0;
  for (const lines of boxes) {
    lines.forEach((part, i) => {
      middles.set(part, top + PAD + (i + 0.5) * LINE * unit);
    });
    top += 2 * PAD + lines.length * LINE * unit + GAP;
  }

  const rows: { part: Part; to: number; limit: boolean; y: number }[] = [];
  const add = (part: Part, to: Target, limit: boolean) => {
    const y = middles.get(part);
    if (to !== null && y !== undefined && middles.has(String(to)))
      rows.push({ part, to, limit, y });
  };
  draft.start.forEach((m, i) => {
    add(partOf(IDLE, i), m.to, false);
  });
  for (const s of draft.states) {
    s.moves.forEach((m, i) => {
      add(partOf(s.id, i), m.to, false);
    });
    add(partOf(s.id, 'limit'), s.after, true);
  }

  const groups = [IDLE, ...draft.states.map((s) => s.id)].flatMap((to) =>
    [false, true].flatMap((limit) => {
      const from = rows.filter((r) => r.to === to && r.limit === limit);
      if (from.length === 0) return [];
      // Both kinds come into one name: the limits' under the rows'.
      const y = (middles.get(String(to)) ?? 0) + (limit ? 4 : -4) * unit;
      const ys = [y, ...from.map((r) => r.y)];
      return [{ to, limit, from, y, low: Math.min(...ys), high: Math.max(...ys), track: 0 }];
    }),
  );
  const tracks: (typeof groups)[] = [];
  for (const net of [...groups].sort((a, b) => a.high - a.low - (b.high - b.low))) {
    const free = tracks.findIndex((on) => on.every((o) => o.high < net.low || net.high < o.low));
    net.track = free < 0 ? tracks.length : free;
    (tracks[net.track] ??= []).push(net);
  }
  const step = Math.min(TRACK, TRACKS_MOST / Math.max(tracks.length, 1)) * unit;
  const x = (track: number) => HEAD * unit + (track + 1) * step;
  const text = (...parts: (string | number)[]) => parts.map(String).join('');
  const ways = new Map<Part, string>();
  const nets = groups.map(({ to, limit, from, y, low, high, track }) => {
    const [at, into] = [x(track), text('H', HEAD * unit)];
    for (const r of from) ways.set(r.part, text('M0 ', r.y, 'H', at, 'V', y, into));
    return {
      to,
      limit,
      y,
      d: text(
        ...from.map((r) => text('M0 ', r.y, 'H', at)),
        text('M', at, ' ', low, 'V', high),
        text('M', at, ' ', y, into),
      ),
    };
  });
  return { boxes, nets, ways, middles, gutter: x(tracks.length - 1) + 2 * unit };
}
