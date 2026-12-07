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
      'The volatility, Sharpe and Sortino computed with a risk-free rate of 4.00% a year (Settings › Calculations).',
    );
    expect(calcText({ annualisation: 'trading_252', risk_free_pct: 0, sigma: 'population' })).toBe(
      'The volatility, Sharpe and Sortino computed with years of 252 trading days, the population standard deviation (n) (Settings › Calculations).',
    );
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
