/**
 * What VaR, ES and the trade plan measure a bar's volatility by (E6, ADR 0071): Yang-Zhang over a
 * month (the default), or, on daily bars of a US stock or ETF with 5m bars, the realized
 * volatility of the last month or the HAR-RV forecast of the next day. A choice that cannot be
 * computed is answered with the reason, never with another estimator's number.
 */
export type UnitVolatility = 'yang_zhang' | 'realized_5m' | 'har_rv';

export const DEFAULT_UNIT_VOLATILITY: UnitVolatility = 'yang_zhang';

export const UNIT_VOLATILITIES: { id: UnitVolatility; label: string }[] = [
  { id: 'yang_zhang', label: 'Yang-Zhang, a month' },
  { id: 'realized_5m', label: 'Realized (5m bars), a month' },
  { id: 'har_rv', label: 'HAR-RV forecast, the next day' },
];

/** The request's parameter: nothing for the default, so its requests stay as they were. */
export function setUnitVolatility(params: URLSearchParams, volatility: UnitVolatility): void {
  if (volatility !== DEFAULT_UNIT_VOLATILITY) params.set('volatility', volatility);
}
