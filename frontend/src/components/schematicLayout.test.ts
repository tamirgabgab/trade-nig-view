import type { Block } from '../api/schematic.ts';
import { blockOf } from '../test/schematicBody.ts';
import {
  cut,
  type Drawing,
  LABEL,
  layOut,
  type Line,
  MOST,
  reached,
  spread,
  startsFolded,
} from './schematicLayout.ts';

const open = () => false;
const block = (op: string, pins: readonly (number | string)[] = [], more: Partial<Block> = {}) =>
  blockOf([], op, op, pins, more);
const input = (name: string) => block(name, [], { kind: 'number' });

/** A seeded generator (mulberry32): the same rules in every run. */
function random(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** A rule of `n` blocks in which every block is read, as the backend answers: parts first. */
function rule(seed: number, n: number): Block[] {
  const next = random(seed);
  const blocks: Block[] = [];
  const unread = new Set<number>();
  for (let id = 0; id < n; id += 1) {
    const inputs = id < 2 || next() < 0.3 ? 0 : 1 + Math.floor(next() * 3);
    const last = id === n - 1;
    const pins = last ? [...unread] : [];
    for (let i = 0; !last && i < inputs; i += 1)
      pins.push(next() < 0.6 && unread.size > 0 ? Math.max(...unread) : Math.floor(next() * id));
    for (const p of pins) unread.delete(p);
    unread.add(id);
    const op = ['and', 'or', 'xor', '<', 'mean 20'][Math.floor(next() * 5)] ?? '<';
    blocks.push(pins.length === 0 ? input(`in ${String(id)}`) : block(op, pins));
  }
  return blocks;
}

const flat = ([, y0, , y1]: Line) => y0 === y1;
const sides = ([x0, y0, x1, y1]: Line) => ({
  left: Math.min(x0, x1),
  right: Math.max(x0, x1),
  top: Math.min(y0, y1),
  bottom: Math.max(y0, y1),
});

/** What a reader of the drawing could not follow. */
function faults(drawing: Drawing): string[] {
  const { boxes, nets } = drawing;
  const wrong: string[] = [];
  boxes.forEach((a, i) => {
    for (const b of boxes.slice(0, i))
      if (a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h)
        wrong.push(`${String(a.id)} is over ${String(b.id)}`);
  });
  for (const net of nets) {
    for (const line of net.lines) {
      const l = sides(line);
      if (line[0] !== line[2] && line[1] !== line[3]) wrong.push(`${String(net.block)} slants`);
      for (const b of boxes)
        if (l.left < b.x + b.w && l.right > b.x && l.top < b.y + b.h && l.bottom > b.y)
          wrong.push(`${String(net.block)} passes ${String(b.id)}`);
      for (const other of nets) {
        if (other.block <= net.block) continue;
        for (const theirs of other.lines) {
          const o = sides(theirs);
          const along =
            flat(line) && flat(theirs)
              ? l.top === o.top && Math.min(l.right, o.right) - Math.max(l.left, o.left) > 0
              : !flat(line) &&
                !flat(theirs) &&
                l.left === o.left &&
                Math.min(l.bottom, o.bottom) - Math.max(l.top, o.top) > 0;
          if (along) wrong.push(`${String(net.block)} shares a line with ${String(other.block)}`);
        }
      }
    }
    // In one piece, from its block to every pin that reads it.
    const joined = new Set([0]);
    for (const i of joined)
      net.lines.forEach((line, j) => {
        const [a, b] = [sides(net.lines[i] ?? line), sides(line)];
        if (a.left <= b.right && b.left <= a.right && a.top <= b.bottom && b.top <= a.bottom)
          joined.add(j);
      });
    if (joined.size !== net.lines.length) wrong.push(`${String(net.block)} is in pieces`);
    const on = (x: number, y: number) =>
      net.lines.map(sides).some((l) => l.left <= x && x <= l.right && l.top <= y && y <= l.bottom);
    const from = boxes.find((b) => b.id === net.block);
    if (from === undefined || !on(from.out.x, from.out.y))
      wrong.push(`${String(net.block)} has no start`);
    for (const b of boxes)
      for (const p of b.pins)
        if (p.block === net.block && !on(p.x, p.y))
          wrong.push(`${String(net.block)} misses a pin of ${String(b.id)}`);
  }
  return wrong;
}

describe('the schematic’s layout (LK12)', () => {
  it('draws random rules with nothing over anything else, and every wire whole', () => {
    for (let seed = 1; seed <= 120; seed += 1) {
      const blocks = rule(seed, 4 + (seed % 40));
      const drawing = layOut(blocks, blocks.length - 1, open);
      expect(drawing.boxes).toHaveLength(blocks.length);
      expect(faults(drawing), `seed ${String(seed)}`).toEqual([]);
      for (const b of drawing.boxes) {
        expect(b.x).toBeGreaterThanOrEqual(0);
        expect(b.x + b.w).toBeLessThanOrEqual(drawing.width);
        expect(b.y).toBeGreaterThanOrEqual(0);
        expect(b.y + b.h).toBeLessThanOrEqual(drawing.height);
      }
    }
  });

  it('stands a block left of its farthest reader, and splits one wire to all of them', () => {
    // close > sma, close < rsi, and: close is read twice.
    const blocks = [input('close'), input('sma'), block('>', [0, 1]), block('<', [0, '30'])];
    blocks.push(block('and', [2, 3]), block('or', [4, 3]));
    const drawing = layOut(blocks, 5, open);
    const column = new Map(drawing.boxes.map((b) => [b.id, b.column]));
    expect([0, 1, 2, 3, 4, 5].map((id) => column.get(id))).toEqual([3, 3, 2, 2, 1, 0]);
    expect(drawing.nets.filter((n) => n.block === 0)).toHaveLength(1);
    expect(drawing.nets.find((n) => n.block === 0)?.dots.length).toBeGreaterThan(0);
    // The result is on the right.
    const root = drawing.boxes.find((b) => b.id === 5);
    expect(Math.max(...drawing.boxes.map((b) => b.x))).toBe(root?.x);
  });

  it('has the four gates’ shapes, the constants at their pins, and grows with the text', () => {
    const blocks = [input('a'), block('<', [0, '30']), block('not', [1]), block('xor', [1, 2])];
    const drawing = layOut(blocks, 3, open);
    expect(drawing.boxes.map((b) => [b.id, b.shape]).sort()).toEqual([
      [0, 'box'],
      [1, 'box'],
      [2, 'not'],
      [3, 'xor'],
    ]);
    const compared = drawing.boxes.find((b) => b.id === 1);
    expect(compared?.pins.map((p) => [p.block, p.text])).toEqual([
      [0, null],
      [null, '30'],
    ]);
    expect(layOut(blocks, 3, open, 1.25).width).toBeCloseTo(1.25 * drawing.width);
  });

  it('leaves out a parameter that no wire carries', () => {
    const blocks = [
      input('close'),
      block('mean 20', [0], {
        pins: [
          { block: 0, read: true, options: [] },
          { text: '20', read: false, options: [] },
        ],
      }),
    ];
    expect(layOut(blocks, 1, open).boxes.find((b) => b.id === 1)?.pins).toHaveLength(1);
  });

  it('draws a folded block as one box and counts what is drawn nowhere else', () => {
    // 0 and 1 go into 2; 0 goes into 3 too.
    const blocks = [input('a'), input('b'), block('and', [0, 1]), block('>', [0, '5'])];
    blocks.push(block('or', [2, 3]));
    const folded = (id: number) => id === 2;
    expect([...reached(blocks, 4, folded)].sort()).toEqual([0, 2, 3, 4]);
    const shut = layOut(blocks, 4, folded).boxes.find((b) => b.id === 2);
    expect(shut).toMatchObject({ folded: true, shape: 'box', hidden: 1, pins: [] });
  });

  it('starts a saved expression folded, and the deep parts of a large rule', () => {
    const saved = [input('a'), block('<', [0, '30']), block('$dip', [1]), block('not', [2])];
    expect([...startsFolded(saved, 3)]).toEqual([2]);
    // The whole of what is drawn is never folded.
    expect(startsFolded(saved.slice(0, 3), 2).size).toBe(0);
    // An or of 14 comparisons of two inputs each: 15 blocks, then 28 more.
    const large: Block[] = [];
    for (let i = 0; i < 14; i += 1) {
      large.push(input(`a${String(i)}`), input(`b${String(i)}`));
      large.push(block('>', [3 * i, 3 * i + 1]));
    }
    large.push(
      block(
        'or',
        Array.from({ length: 14 }, (_, i) => 3 * i + 2),
      ),
    );
    const folded = startsFolded(large, 42);
    expect(folded.size).toBe(14);
    expect(reached(large, 42, (id) => folded.has(id)).size).toBeLessThanOrEqual(MOST);
    // Its own parts are drawn even when they are many.
    expect(startsFolded([...Array.from({ length: 40 }, () => input('a'))], 0).size).toBe(0);
  });

  it('cuts a long label', () => {
    expect(cut('rsi(14)')).toBe('rsi(14)');
    expect(cut('x'.repeat(40))).toBe(`${'x'.repeat(LABEL - 1)}…`);
  });

  it('spreads the heights the least that keeps them apart', () => {
    expect(spread([0, 100], [0, 20])).toEqual([0, 100]);
    expect(spread([10, 10], [0, 20])).toEqual([0, 20]);
    expect(spread([10, 10, 10], [0, 20, 20])).toEqual([-10, 10, 30]);
  });
});
