import { DEFAULT_CALC, type Calc } from '../store/calcSettings.ts';
import { format } from './formatNumber.ts';

const YEARS: Record<Calc['annualisation'], string> = {
  measured: 'the measured year',
  calendar_365: 'years of 365 days',
  trading_252: 'years of 252 trading days',
};

/**
 * The values a run's metrics were computed with, where they differ from the app's (DEF6, ADR
 * 0131); null when all are the defaults, so a run saved before reads as it did.
 */
export function calcText(calc: Calc | undefined): string | null {
  if (calc === undefined) return null;
  const parts = [
    calc.annualisation === DEFAULT_CALC.annualisation ? null : YEARS[calc.annualisation],
    calc.risk_free_pct === DEFAULT_CALC.risk_free_pct || calc.cash_interest
      ? null
      : `a risk-free rate of ${format(calc.risk_free_pct, 'percent')} a year`,
    calc.sigma === DEFAULT_CALC.sigma ? null : 'the population standard deviation (n)',
  ].filter((p) => p !== null);
  const text = [
    calc.cash_interest && calc.risk_free_pct > 0
      ? `Idle cash earns ${format(calc.risk_free_pct, 'percent')} a year; the Sharpe and Sortino read the return above it.`
      : null,
    parts.length === 0
      ? null
      : `The volatility, Sharpe and Sortino computed with ${parts.join(', ')}.`,
  ].filter((p) => p !== null);
  return text.length === 0 ? null : `${text.join(' ')} (Settings › Calculations)`;
}
