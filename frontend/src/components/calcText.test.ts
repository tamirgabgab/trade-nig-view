import { describe, expect, it } from 'vitest';

import { DEFAULT_CALC } from '../store/calcSettings.ts';
import { calcText } from './calcText.ts';
import { nearestLevel } from './riskView.ts';

describe('calcText', () => {
  it('says nothing at the defaults or for a run saved before DEF6', () => {
    expect(calcText(DEFAULT_CALC)).toBeNull();
    expect(calcText(undefined)).toBeNull();
  });

  it('names only what differs, each number through format()', () => {
    expect(calcText({ ...DEFAULT_CALC, risk_free_pct: 4 })).toBe(
      'The volatility, Sharpe and Sortino computed with a risk-free rate of 4.00% a year. (Settings › Calculations)',
    );
    const other = { ...DEFAULT_CALC, annualisation: 'trading_252', sigma: 'population' } as const;
    expect(calcText(other)).toBe(
      'The volatility, Sharpe and Sortino computed with years of 252 trading days, the population standard deviation (n). (Settings › Calculations)',
    );
  });

  it('names the interest on idle cash instead of the rate it measures by (BT1)', () => {
    const paid = { ...DEFAULT_CALC, risk_free_pct: 2, cash_interest: true };
    expect(calcText(paid)).toBe(
      'Idle cash earns 2.00% a year; the Sharpe and Sortino read the return above it. (Settings › Calculations)',
    );
    expect(calcText({ ...paid, risk_free_pct: 0 })).toBeNull();
    expect(calcText({ ...paid, sigma: 'population' })).toContain('above it. The volatility, ');
  });
});

describe('nearestLevel', () => {
  it('keeps a chosen level and moves another to the nearest chosen', () => {
    expect(nearestLevel([0.9, 0.95, 0.99], 0.99)).toBe(0.99);
    expect(nearestLevel([0.8, 0.9], 0.99)).toBe(0.9);
    expect(nearestLevel([0.975, 0.995], 0.99)).toBe(0.995);
    expect(nearestLevel([0.8], 0.95)).toBe(0.8);
  });
});
