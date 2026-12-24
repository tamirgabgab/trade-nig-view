import { CURRENCY_DEFAULTS, setCurrencySettings } from '../components/formatNumber.ts';
import {
  cardShekels,
  fx,
  percent,
  plainPercent,
  price,
  ratePoints,
  shekels,
  signedShekels,
  yearsNumber,
} from './plannerFormat.ts';

describe('planner formats', () => {
  it('shows a share with two decimals', () => {
    expect([0.1, 0.075, 0, 0.004].map(plainPercent)).toEqual(['10.00%', '7.50%', '0.00%', '0.40%']);
  });

  it('signs a change in shekels, and leaves a change of nothing unsigned', () => {
    expect(signedShekels(300_000)).toBe('+₪300,000.00');
    expect(signedShekels(-340_000.4)).toBe('−₪340,000.40');
    expect(signedShekels(0.3)).toBe('+₪0.30');
    expect(signedShekels(-0.3)).toBe('−₪0.30');
    expect(signedShekels(0.004)).toBe('₪0.00');
    expect(signedShekels(-0.004)).toBe('₪0.00');
  });

  it('writes a card’s change in the card’s own currency, and a rate’s in points (UI1)', () => {
    expect(signedShekels(100_000, 4)).toBe('+₪100,000.00');
    setCurrencySettings({ ...CURRENCY_DEFAULTS, home: 'USD' });
    expect([cardShekels(100_000, 4), signedShekels(100_000, 4), signedShekels(100_000)]).toEqual([
      '$25,000.00',
      '+$25,000.00',
      '+₪100,000.00',
    ]);
    setCurrencySettings(CURRENCY_DEFAULTS);
    expect([0.0132, -0.008, 0].map(ratePoints)).toEqual([
      '+1.32 points',
      '−0.80 points',
      '0.00 points',
    ]);
  });

  it('shows shekels with their agorot, with a real minus sign', () => {
    expect(shekels(1234567.4)).toBe('₪1,234,567.40');
    expect(shekels(-62.5)).toBe('−₪62.50');
    expect(shekels(-0.2)).toBe('−₪0.20');
    expect(shekels(-0.002)).toBe('₪0.00');
  });

  it('shows fractions as percentages and a dash for no value', () => {
    expect(percent(0.07123)).toBe('7.12%');
    expect(percent(-0.5)).toBe('−50.00%');
    expect(percent(null)).toBe('—');
  });

  it('shows prices with 2 decimals and the exchange rate with 3', () => {
    expect(price(412.3)).toBe('412.30');
    expect(price(3.6542)).toBe('3.65');
    expect(price(null)).toBe('—');
    expect(fx(3.6542)).toBe('3.654');
  });

  it('shows whole years with no point and a part of one with two digits', () => {
    expect([30, 2.5].map(yearsNumber)).toEqual(['30', '2.50']);
  });
});
