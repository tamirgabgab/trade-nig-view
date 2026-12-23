import type { BoardCondition, BoardSnapshot, WatchRow } from '../api/board.ts';

/** A condition as the backend serves it (LK8), with what a test changes. */
export const boardCondition = (over: Partial<BoardCondition> = {}): BoardCondition => ({
  group: 0,
  depth: 0,
  label: 'Price > SMA 20',
  left: 98,
  right: 100,
  kind: 'price',
  met: false,
  gap: 2,
  sigma: 1.25,
  pct: 2,
  atr: 0.5,
  note: null,
  value_text: null,
  ...over,
});

/** A board row as the backend serves it (NT6), with what a test changes. */
export const boardRow = (over: Partial<WatchRow> & Pick<WatchRow, 'symbol'>): WatchRow => ({
  key: `w1|${over.symbol}`,
  alert_id: 'w1',
  title: 'Above SMA',
  interval: '1D',
  research: false,
  strategy: false,
  state: 'not_met',
  rearm_in: null,
  cool: 0,
  warming: false,
  met: 0,
  total: 1,
  needed: 1,
  deciding: 0,
  groups: [{ label: 'all of', met: false, score: null, kind: 'count' }],
  conditions: [boardCondition()],
  bar: 1_765_000_000,
  closed_at: 1_765_000_000,
  close: 98,
  decimals: 2,
  checked_at: 1_765_000_100,
  next_check: 1_765_086_400,
  reason: null,
  machine: null,
  paused: false,
  muted: false,
  telegram: true,
  ...over,
});

export const boardSnapshot = (rows: WatchRow[], seq = 3): BoardSnapshot => ({
  boot: 'b1',
  seq,
  rows,
  prices: {},
  telegram: { state: 'ok', capped: false },
});
