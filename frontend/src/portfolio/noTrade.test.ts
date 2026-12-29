import type { LedgerPlan, LedgerPlanIn } from '../api/ledger.ts';
import { noTrade } from './noTrade.ts';

const group = (name: string, weight: number, target: number) => ({
  name,
  value: weight * 1000,
  weight,
  target,
  drift: weight - target,
  drift_value: (weight - target) * 1000,
});
const plan = (after: LedgerPlan['after'], more: Partial<LedgerPlan> = {}): LedgerPlan => ({
  trades: [],
  conversions: [],
  dropped: [],
  tax_by_account: [],
  fees: 0,
  tax: 0,
  cost: 0,
  unfilled: [],
  before: after,
  after,
  warnings: [],
  ...more,
});
const ask = (more: Partial<LedgerPlanIn> = {}): LedgerPlanIn => ({
  dimension: 'holding',
  mode: 'new_money',
  new_money: 0,
  account_id: 1,
  ...more,
});
const far = [group('Cash', 0.1, 0.1), group('AAA', 0.3, 0.6), group('BBB', 0.6, 0.3)];

describe('why a plan has no trade (DH0)', () => {
  it('says near only within the rule of Settings', () => {
    const near = plan([group('AAA', 0.62, 0.6), group('Cash', 0.38, 0.4)]);
    expect(noTrade(near, ask(), 5)).toBe('No trade: every group is within 5.00% of its target.');
    expect(noTrade(near, ask(), 1)).toMatch(/^No trade, and AAA is at 62\.00% against .* 60\.00%:/);
  });

  it('by currency says that the cash is not converted', () => {
    const shekels = plan([group('ILS', 0.99, 0.5), group('USD', 0.01, 0.5)]);
    const said = noTrade(shekels, ask({ dimension: 'currency' }), 5);
    expect(said).toContain('ILS is at 99.00% against a target of 50.00%');
    expect(said).toContain('does not convert the cash an account already has');
    expect(said).toContain('or plan with sales');
    expect(noTrade(shekels, ask({ dimension: 'currency', mode: 'with_sales' }), 5)).toMatch(
      /has\. Type new money\.$/,
    );
  });

  it.each([
    ['no cash to spend', plan(far), ask(), 'no cash is above its target. Type new money'],
    ['new money that stays cash', plan(far), ask({ new_money: 10 }), 'with the new money in it'],
    [
      'cash of less than a unit',
      plan([group('Cash', 0.2, 0.1), group('AAA', 0.2, 0.9), group('BBB', 0.6, 0)]),
      ask({ new_money: 10 }),
      'the cash above its target does not buy a whole unit',
    ],
    [
      'a fund above its target',
      plan(far),
      ask({ mode: 'with_sales' }),
      'can be sold in whole units',
    ],
    [
      'by account, with money for another one',
      plan(far),
      ask({ dimension: 'account', new_money: 50_000 }),
      'only the account it goes into',
    ],
    [
      'by currency, less than a unit',
      plan(far),
      ask({ dimension: 'currency', new_money: 10 }),
      'The new money does not buy a whole unit',
    ],
    [
      'nothing to buy',
      plan(far, { unfilled: [{ group: 'AAA', missing: 300 }] }),
      ask({ new_money: 100 }),
      'nothing that trades can be bought for AAA.',
    ],
    [
      'trades left out',
      plan(far, {
        dropped: [
          {
            account_id: 1,
            symbol: 'AAA',
            side: 'buy',
            units: 1,
            price: 10,
            currency: 'ILS',
            group: 'AAA',
            gross: 10,
            fee: 0,
            gross_ils: 10,
            fee_ils: 0,
            taxable: null,
            tax: 0,
            reason: 'Below the smallest trade',
          },
        ],
      }),
      ask({ new_money: 100 }),
      'left out, for the reason below',
    ],
  ])('%s', (_, made, asked, reason) => {
    expect(noTrade(made, asked, 5)).toContain(reason);
  });
});
