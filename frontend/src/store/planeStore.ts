import { create } from 'zustand';

/** What the Phase plane shows (LK10): two numbers typed by hand, a watcher's rule, or an
 *  Expression indicator on the chart. */
export type PlaneTarget =
  { kind: 'pair' } | { kind: 'watcher'; alertId: string } | { kind: 'expression'; uid: string };

export interface PlanePair {
  x: string;
  y: string;
  /** True in the shaded region ('': none). */
  condition: string;
}

/** Pairs to start from, each with a condition to change. */
export const PLANE_PAIRS = [
  {
    name: 'RSI and ADX',
    x: 'rsi(14)',
    y: 'adx(14)',
    condition: 'rsi(14) < 40 and adx(14) > 20',
  },
  {
    name: 'RSI and distance from SMA 200',
    x: 'rsi(14)',
    y: '100 * (close / sma(200) - 1)',
    condition: 'rsi(14) < 40 and close > sma(200)',
  },
  {
    name: 'RSI and its 5-bar change',
    x: 'rsi(14)',
    y: 'change(rsi(14), 5)',
    condition: 'rsi(14) < 40 and change(rsi(14), 5) > 0',
  },
  {
    name: 'Volume and volatility ranks',
    x: 'percentile_rank(volume, 250)',
    y: 'percentile_rank(hv(20), 250)',
    condition: 'percentile_rank(volume, 250) > 80 and percentile_rank(hv(20), 250) < 50',
  },
] as const satisfies readonly (PlanePair & { name: string })[];

export const TRAILS = [10, 30, 60, 120] as const;
export type Trail = (typeof TRAILS)[number];

interface PlaneState {
  target: PlaneTarget;
  /** The rule's numbers across and up, by their places in the answer's `quantities`. */
  axes: readonly [number, number];
  pair: PlanePair;
  trail: Trail;
  show: (target: PlaneTarget) => void;
  /** Put number `place` on an axis; the one on the other axis already: the two change places. */
  pick: (axis: 0 | 1, place: number) => void;
  setPair: (change: Partial<PlanePair>) => void;
  setTrail: (trail: Trail) => void;
}

/** Not remembered after a reload. */
export const usePlaneStore = create<PlaneState>()((set) => ({
  target: { kind: 'pair' },
  axes: [0, 1],
  pair: PLANE_PAIRS[0],
  trail: 30,
  show: (target) => {
    set({ target, axes: [0, 1] });
  },
  pick: (axis, place) => {
    set(({ axes: [x, y] }) => ({
      axes: axis === 0 ? [place, place === y ? x : y] : [place === x ? y : x, place],
    }));
  },
  setPair: (change) => {
    set((s) => ({ pair: { ...s.pair, ...change } }));
  },
  setTrail: (trail) => {
    set({ trail });
  },
}));
