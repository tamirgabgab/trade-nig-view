import type { ConstrainedPoint } from '../api/sectors.ts';

/** QB2b's constrained portfolios (ADR 0145). */
export const CONSTRAINED_NAMES: Record<ConstrainedPoint['name'], string> = {
  equal: '1/N',
  min_variance: 'Minimum variance',
  optimum: 'Mean-variance',
  capped: 'Long-only, capped',
  l1: 'L1 limit',
  l2: 'L2 (ridge)',
  turnover: 'Turnover cost',
  mad: 'Least MAD',
  style: 'Style replica',
};
