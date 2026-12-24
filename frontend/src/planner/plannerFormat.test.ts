import {
  cardSince,
  fx,
  percent,
  plainPercent,
  pointsSince,
  price,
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

  it('writes a change as the two cards show it, each at its own run’s rate (UI1)', () => {
    expect(cardSince('ILS', [370_000, 3.7], [350_000, 3.5])).toBe('+₪20,000.00');
    // $100,000 then and now: the shekel moved, the dollars did not.
    expect(cardSince('USD', [370_000, 3.7], [350_000, 3.5])).toBe('$0.00');
    expect(cardSince('USD', [370_000, 3.7], [350_000, 4])).toBe('+$12,500.00');
    // A run with no dollar in it is shown in shekels.
    expect(cardSince('USD', [370_000, null], [350_000, 3.5])).toBe('+₪20,000.00');
    expect(pointsSince(0.0632, 0.05)).toBe('+1.32 points');
    expect(pointsSince(0.05, 0.05)).toBe('0.00 points');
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
