import { fromMachine, IDLE, type MachineDraft, type Target } from './machineDraft.ts';
import { GAP, HEAD, layOut, LINE, PAD, partOf } from './machineLayout.ts';
import templates from './machineTemplates.json';

/** A seeded generator (mulberry32): the same machines in every run. */
function random(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** A machine of any shape: rows to its own state, removed targets and states in no order too. */
function machine(seed: number): MachineDraft {
  const next = random(seed);
  const upTo = (n: number) => Math.floor(next() * (n + 1));
  const ids = Array.from({ length: 1 + upTo(7) }, (_, i) => 3 * i + 1).reverse();
  const to = (): Target => (next() < 0.1 ? null : ([IDLE, ...ids][upTo(ids.length)] ?? IDLE));
  const moves = (n: number) => Array.from({ length: n }, () => ({ when: 'close > 1', to: to() }));
  return {
    start: moves(upTo(6)),
    states: ids.map((id) => ({
      id,
      name: `S${String(id)}`,
      moves: moves(upTo(6)),
      limit: 20,
      after: to(),
      ring: false,
      remember: Array.from({ length: upTo(4) }, () => ({ name: 'x', expr: 'close' })),
    })),
    cancel: next() < 0.5 ? '' : 'close < 1',
  };
}

/** The upright stretches of a path: `[x, low, high]`. */
const uprights = (d: string) =>
  [...d.matchAll(/M([\d.]+) ([\d.]+)V([\d.]+)/g)].map(
    ([, x, a, b]) => [Number(x), Number(a), Number(b)] as const,
  );

describe('where a state machine’s lines and arrows go (LK15)', () => {
  it('puts the states one under another, a line for each row, and an arrow a target', () => {
    const draft = fromMachine((templates[0] as (typeof templates)[number]).machine);
    const { boxes, nets, ways, middles } = layOut(draft, 1);
    expect(boxes).toEqual([
      ['0', '0 0'],
      ['1', '1 @0', '1 0', '1 limit'],
      ['2', '2 @0', '2 0', '2 limit'],
      ['3', '3 limit'],
      ['cancel', 'cancel when'],
    ]);
    expect(middles.get('0')).toBe(PAD + LINE / 2);
    expect(middles.get('1')).toBe(3 * PAD + 2 * LINE + GAP + LINE / 2);
    // The three limits go to Idle by one arrow, dashed; each row has its own.
    expect(nets.map((n) => [n.to, n.limit])).toEqual([
      [IDLE, true],
      [1, false],
      [2, false],
      [3, false],
    ]);
    expect([...ways.keys()]).toEqual(['1 limit', '2 limit', '3 limit', '0 0', '1 0', '2 0']);
    expect(ways.get('2 0')).toBe(
      `M0 ${String(middles.get('2 0'))}H15V${String((middles.get('3') ?? 0) - 4)}H${String(HEAD)}`,
    );
  });

  it('has a line that adds a row, and the cancel, when it is edited', () => {
    const draft = { ...machine(1), start: [], cancel: '' };
    expect(layOut(draft, 1).boxes.flat()).not.toContain('cancel');
    expect(layOut(draft, 1, true).boxes[0]).toEqual(['0', '0 add']);
    expect(layOut(draft, 1, true).boxes.at(-1)).toEqual(['cancel', 'cancel when']);
    const full = { ...draft, start: Array.from({ length: 6 }, () => ({ when: '', to: IDLE })) };
    expect(layOut(full, 1, true).boxes[0]).toHaveLength(7); // no seventh row
  });

  it('leads every row to its state and never lays one arrow on another, whatever the machine', () => {
    for (let seed = 0; seed < 300; seed += 1) {
      const draft = machine(seed);
      const { nets, ways, middles, gutter } = layOut(draft, 1);
      const target = new Map<string, Target>([
        ...draft.start.map((m, i) => [partOf(IDLE, i), m.to] as const),
        ...draft.states.flatMap((s) => [
          ...s.moves.map((m, i) => [partOf(s.id, i), m.to] as const),
          [partOf(s.id, 'limit'), s.after] as const,
        ]),
      ]);
      for (const [part, to] of target) {
        const way = /^M0 ([\d.]+)H[\d.]+V([\d.]+)H6$/.exec(ways.get(part) ?? '');
        expect(way === null, `${String(seed)}: ${part}`).toBe(to === null);
        if (way === null) continue;
        expect(Number(way[1])).toBe(middles.get(part));
        const into = Number(way[2]) - (middles.get(String(to)) ?? NaN);
        expect(into).toBe(part.endsWith('limit') ? 4 : -4);
      }
      const lines = nets.flatMap((n) => uprights(n.d));
      lines.forEach(([x, low, high], i) => {
        expect(x).toBeLessThan(gutter);
        for (const [x2, low2, high2] of lines.slice(i + 1))
          expect(x !== x2 || high < low2 || high2 < low, `seed ${String(seed)}`).toBe(true);
      });
      expect(gutter).toBeLessThan(110); // of a panel's 300
    }
  });
});
