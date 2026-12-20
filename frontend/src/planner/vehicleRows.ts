import type { MarketResult } from '../api/planner.ts';

/** One line of the savings-vehicles table (and of its CSV file). */
export interface VehicleRow {
  vehicle: string;
  deposited: number | null;
  above: number | null;
  value: number | null;
  tax: number | null;
  fees: number | null;
  net_value: number;
  xirr_net: number | null;
  /** Net value less the market account's. */
  difference: number;
  locked_until: string | null;
}

/** The market account, then each vehicle on the same deposits (M5). Under a deposit rule (TY4)
 * the funds get what the account bought: its row leaves out the dip's cash, which would wait
 * beside a fund alike, and counts the money sold above the path (its net XIRR does already). */
export function vehicleRows({
  summary,
  vehicles,
  deposits,
  deposit_rule: rule,
}: MarketResult): VehicleRow[] {
  const dip = rule?.kind === 'dip';
  const account = summary.net_value - (dip ? rule.cash : 0) + (rule?.rule.taken ?? 0);
  const rows: VehicleRow[] = [
    {
      vehicle: 'Market account',
      deposited: dip ? deposits.reduce((sum, d) => sum + d.amount, 0) : summary.deposited,
      above: null,
      value: summary.value,
      // Israel's: the tax withheld abroad is out of every row's value alike.
      tax: summary.tax + summary.dividend_tax - summary.foreign_tax,
      fees: summary.deposit_fees + summary.commissions + summary.account_fees,
      net_value: account,
      xirr_net: dip ? (rule.account_xirr_net ?? null) : summary.xirr_net,
      difference: 0,
      locked_until: null,
    },
  ];
  for (const v of vehicles) {
    const study = v.kind === 'study_fund';
    rows.push({
      vehicle: study ? 'Study fund' : 'Provident fund, as a lump sum',
      deposited: v.deposited,
      above: v.above,
      value: v.value,
      tax: v.tax,
      fees: v.fees,
      net_value: v.net_value,
      xirr_net: v.xirr_net,
      difference: v.net_value - account,
      locked_until: v.locked_until,
    });
    if (v.annuity_value !== null) {
      rows.push({
        vehicle: 'Provident fund, as an annuity (no tax on the fund)',
        deposited: null,
        above: null,
        value: null,
        tax: null,
        fees: null,
        net_value: v.annuity_value,
        xirr_net: null,
        difference: v.annuity_value - account,
        locked_until: null,
      });
    }
  }
  return rows;
}
