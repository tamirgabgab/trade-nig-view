import { setUnitVolatility, UNIT_VOLATILITIES } from './unitVolatility.ts';

describe('setUnitVolatility', () => {
  it('leaves the default request as it was and names any other choice', () => {
    const params = new URLSearchParams({ symbol: 'AAPL' });
    setUnitVolatility(params, 'yang_zhang');
    expect(params.toString()).toBe('symbol=AAPL');
    setUnitVolatility(params, 'har_rv');
    expect(params.get('volatility')).toBe('har_rv');
    expect(UNIT_VOLATILITIES.map((u) => u.id)).toEqual(['yang_zhang', 'realized_5m', 'har_rv']);
  });
});
