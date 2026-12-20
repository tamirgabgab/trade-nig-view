import type { SimulationResult, WithdrawManyResult } from '../api/planner.ts';
import { inline, percent, shekels } from './plannerFormat.ts';
import { quantile } from './sampleStats.ts';

/** A measure, without the crisis and with it first. */
export type CrisisRow = [label: string, without: string, withIt: string];

/** Compare's worlds with the crisis first (`stressed`) beside the same worlds without it. */
export function compareCrisisRows(
  plain: SimulationResult,
  stressed: SimulationResult,
  [x, y]: readonly [string, string],
): CrisisRow[] {
  const both = (label: string, cell: (r: SimulationResult) => string): CrisisRow => [
    label,
    cell(plain),
    cell(stressed),
  ];
  return [
    both(`${x}: median end value, real`, (r) => shekels(r.x.wealth_real.p50)),
    both(`${x}: 5% percentile, real`, (r) => shekels(r.x.wealth_real.p5)),
    both(`${y}: median end value, real`, (r) => shekels(r.y.wealth_real.p50)),
    both(`${y}: 5% percentile, real`, (r) => shekels(r.y.wealth_real.p5)),
    both(`P(${x} > ${inline(y)})`, (r) => percent(r.p_win)),
  ];
}

/** Withdraw's worlds with the crisis first beside the same worlds without it. */
export function withdrawCrisisRows(
  plain: WithdrawManyResult,
  stressed: WithdrawManyResult,
): CrisisRow[] {
  const lasted = (r: WithdrawManyResult) =>
    percent(r.realizations.filter((w) => w.depleted_month === null).length / r.count);
  const left = (r: WithdrawManyResult, q: number) =>
    shekels(
      quantile(
        r.realizations.map((w) => w.left_real).sort((a, b) => a - b),
        q,
      ),
    );
  return [
    ['Lasts the whole plan', lasted(plain), lasted(stressed)],
    ['Median left, real', left(plain, 0.5), left(stressed, 0.5)],
    ['5% percentile left, real', left(plain, 0.05), left(stressed, 0.05)],
  ];
}
