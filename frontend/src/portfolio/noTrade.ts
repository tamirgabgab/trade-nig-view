import type { LedgerPlan, LedgerPlanIn } from '../api/ledger.ts';
import { format, formatFraction } from '../components/formatNumber.ts';

/**
 * Why a plan lists no trade (DH0, ADR 0290): every group is within `within` percent of its target
 * (Settings › Portfolio's rule), or the group farthest from it and what stands in the way.
 */
export function noTrade(plan: LedgerPlan, asked: LedgerPlanIn, within: number): string {
  const [far] = [...plan.after].sort((a, b) => Math.abs(b.drift ?? 0) - Math.abs(a.drift ?? 0));
  if (far === undefined || Math.abs(far.drift ?? 0) * 100 <= within)
    return `No trade: every group is within ${format(within, 'percent')} of its target.`;
  return `No trade, and ${far.name} is at ${formatFraction(far.weight)} against a target of ${formatFraction(far.target)}: ${why(plan, asked)}`;
}

function why(plan: LedgerPlan, { dimension, mode, new_money }: LedgerPlanIn): string {
  if (plan.dropped.length > 0) return 'every trade it takes is left out, for the reason below.';
  if (plan.unfilled.length > 0) return 'nothing that trades can be bought for it.';
  if (new_money === 0) {
    if (dimension === 'account')
      return 'money does not move between accounts, so only new money changes them.';
    const more = mode === 'new_money' ? 'Type new money, or plan with sales.' : 'Type new money.';
    if (dimension === 'currency')
      return `the plan buys with new money and with sales, and does not convert the cash an account already has. ${more}`;
    // In the other dimensions cash is a group of its own, and what is above its target is spent.
    const cash = plan.after.find((g) => g.name === 'Cash')?.drift ?? 0;
    if (mode === 'new_money' && cash <= 0) return `no cash is above its target. ${more}`;
  }
  return 'what it may spend, or sell, is less than a whole unit.';
}
