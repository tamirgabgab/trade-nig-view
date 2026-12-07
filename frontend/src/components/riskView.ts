import type { Risk, RiskTail } from '../api/risk.ts';
import { HORIZON_LABELS } from './volatilityFormat.ts';

/** The side, horizon and confidence the Risk tab reads its VaR at. */
export interface RiskView {
  side: RiskTail;
  horizon: string;
  level: number;
}

export const DEFAULT_RISK_VIEW: RiskView = { side: 'long', horizon: 'bar', level: 0.99 };

/** `level` if it is one of `levels`, else the nearest of them (a my default not chosen, DEF6). */
export const nearestLevel = (levels: readonly number[], level: number): number =>
  levels.reduce(
    (best, l) => (Math.abs(l - level) < Math.abs(best - level) ? l : best),
    levels[0] ?? level,
  );

export const riskHorizonLabel = (h: string) => HORIZON_LABELS[h] ?? (h === 'bar' ? 'Next bar' : h);

/** The horizons a response holds, in its order. */
export const riskHorizons = (risk: Risk) => [...new Set(risk.estimates.map((e) => e.horizon))];

/** The view with its horizon one the response holds (else the next bar). */
export const resolveRiskView = (risk: Risk, view: RiskView): RiskView =>
  riskHorizons(risk).includes(view.horizon) ? view : { ...view, horizon: 'bar' };
