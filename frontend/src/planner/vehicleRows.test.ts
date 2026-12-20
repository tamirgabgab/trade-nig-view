import type { MarketResult } from '../api/planner.ts';
import { vehicleRows } from './vehicleRows.ts';

const fund = {
  kind: 'study_fund',
  deposited: 70_000,
  above: 0,
  value: 95_000,
  tax: 0,
  fees: 1000,
  net_value: 95_000,
  xirr_net: 0.08,
  annuity_value: null,
  locked_until: null,
};
const side = { deposited: 100_000, taken: 0, largest: 30_000, net_value: 0, xirr_net: 0.07 };
const rule = {
  rule: side,
  plain: side,
  decided: 10,
  cash: 0,
  interest: 0,
  interest_tax: 0,
  bought: 0,
  account_xirr_net: null,
  sales: [],
};

function result(summary: object, deposit_rule: object): MarketResult {
  return {
    summary: { deposited: 100_000, net_value: 120_000, xirr_net: 0.06, ...summary },
    vehicles: [fund],
    deposits: [{ amount: 30_000 }, { amount: 40_000 }],
    deposit_rule,
  } as unknown as MarketResult;
}

describe('vehicleRows under a deposit rule (TY4)', () => {
  it('leaves the dip’s cash out of the account, as it would wait beside a fund alike', () => {
    const dip = { ...rule, kind: 'dip', cash: 31_000, account_xirr_net: 0.09 };
    const [account, study] = vehicleRows(result({}, dip));
    expect(account).toMatchObject({ deposited: 70_000, net_value: 89_000, xirr_net: 0.09 });
    expect(study?.difference).toBe(6000);
  });

  it('counts the money sold above the path in the account', () => {
    const sold = { ...rule, kind: 'value_averaging', rule: { ...side, taken: 10_000 } };
    const [account, study] = vehicleRows(result({ deposited: 70_000 }, sold));
    expect(account).toMatchObject({ deposited: 70_000, net_value: 130_000, xirr_net: 0.06 });
    expect(study?.difference).toBe(-35_000);
  });
});
