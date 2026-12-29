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
  if (plan.unfilled.length > 0)
    return `nothing that trades can be bought for ${plan.unfilled.map((u) => u.group).join(', ')}.`;
  if (dimension === 'account')
    return 'money does not move between accounts, and new money changes only the account it goes into.';
  const more = mode === 'new_money' ? 'Type new money, or plan with sales.' : 'Type new money.';
  if (dimension === 'currency')
    return `the plan buys with new money and with sales, and does not convert the cash an account already has. ${new_money > 0 ? 'The new money does not buy a whole unit.' : more}`;
  // In the other dimensions cash is a group of its own, and what is above its target is spent.
  if ((plan.after.find((g) => g.name === 'Cash')?.drift ?? 0) > 0)
    return 'the cash above its target does not buy a whole unit.';
  if (mode === 'with_sales')
    return 'no cash is above its target, and nothing above its target can be sold in whole units.';
  return new_money > 0
    ? 'no cash is above its target, with the new money in it.'
    : `no cash is above its target. ${more}`;
}
