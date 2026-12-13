import type { Condition, Operand, Strategy } from '../api/strategies.ts';

/** The borrow a short on the s-score pays by default, % a year (QB-D16, as the leaderboard). */
export const S_SCORE_BORROW_PCT = 1;

/** A rules strategy with a short entry whose entry, filters or short order reads a
 * `residual_mr` indicator (the backend's `_shorts_on_residual`). */
export function shortsOnSScore(strategy: Strategy): boolean {
  if (strategy.kind !== 'rules') return false;
  const entry: Condition[][] = strategy.short?.entry ?? [];
  if (entry.length === 0) return false;
  const ids = new Set(
    (strategy.indicators ?? []).flatMap((ind, i) => (ind.id === 'residual_mr' ? [i] : [])),
  );
  const groups: Condition[][] = [...entry, ...(strategy.filters ?? [])];
  const ops: Operand[] = groups.flat().flatMap((c) => [c.left, c.right]);
  if (strategy.entry?.short_at) ops.push(strategy.entry.short_at);
  return ops.some((op) => op.indicator != null && ids.has(op.indicator));
}
