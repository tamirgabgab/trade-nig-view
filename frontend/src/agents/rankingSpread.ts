import type { FeatureTest } from '../api/ranking.ts';

/** The top quantile over the bottom one in the direction set in advance (`sign`, QB-D1): gross, and
 * net of both legs' round trips, each group's cost being its gross less its net (each stock pays
 * its own: its measured spread, or Cost a side, QB-D2). */
export function spread(t: FeatureTest, sign: number): [number | null, number | null] {
  const g = t.gross;
  const n = t.net;
  const [glo, ghi, nlo, nhi] = [g[0], g[g.length - 1], n[0], n[n.length - 1]];
  if (glo == null || ghi == null || nlo == null || nhi == null) return [null, null];
  const gross = sign < 0 ? glo - ghi : ghi - glo;
  return [gross, gross - (ghi - nhi) - (glo - nlo)];
}
