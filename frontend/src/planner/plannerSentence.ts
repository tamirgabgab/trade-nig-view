/**
 * Each Planner result's sentence (UT7): the tab's question answered from the run's own values,
 * real (in shekels of the plan's first day) with the nominal in brackets where the run has both.
 * Nothing is computed here that the cards do not show; every number goes through `format`.
 */
import type {
  EquityPlan,
  EquityWorlds,
  HomeResult,
  MarketResult,
  ScenarioResult,
  SimulationResult,
  StudyResult,
  WithdrawManyResult,
  WithdrawResult,
} from '../api/planner.ts';
import { datesIn, formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { inline, percent, shekels, signedShekels, span } from './plannerFormat.ts';

const both = (real: number, nominal: number) => `${shekels(real)} real (${shekels(nominal)})`;
const signedBoth = (real: number, nominal: number) =>
  `${signedShekels(real)} real (${signedShekels(nominal)})`;
const count = (n: number) => format(n, 'count');
const on = (day: string | undefined) => (day === undefined ? '' : ` on ${formatDay(day)}`);

/** Market: what the deposits are worth on the day everything is sold, after fees and tax. */
export function marketStory(result: MarketResult): string {
  const s = result.summary;
  return (
    `Sold${on(result.path.at(-1)?.date)}, the deposits leave ${both(s.net_value_real, s.net_value)} ` +
    `after fees and tax, from ${shekels(s.deposited)} put in: ${percent(s.xirr_net)} a year, net.`
  );
}

/** The apartment: what the sale leaves, and the yearly return on the cash put in. */
export function homeStory(result: HomeResult): string {
  const s = result.summary;
  return (
    `Sold${on(result.path.at(-1)?.date)}, the apartment leaves ` +
    `${both(s.net_worth_real, s.net_worth)} after its costs, the mortgage and the tax: ` +
    `${percent(s.xirr)} a year on the cash put in.`
  );
}

/** Compare, one history: which option ends ahead, and by how much. */
export function scenarioStory(result: ScenarioResult, [x, y]: [string, string]): string {
  const ahead = result.difference_real >= 0;
  const [winner, loser] = ahead ? [x, y] : [y, x];
  const sign = ahead ? 1 : -1;
  if (result.difference === 0) return `${x} and ${inline(y)} end even on ${datesIn(result.end)}.`;
  return (
    `On ${datesIn(result.end)}, ${winner} ends ` +
    `${both(sign * result.difference_real, sign * result.difference)} ahead of ${inline(loser)}, ` +
    `from the same ${shekels(result.spent)} put in by each.`
  );
}

/** Compare, every start of history: how often the first option won, and the median gap. */
export function studyStory(result: StudyResult, [x, y]: [string, string]): string {
  const s = result.summary;
  return (
    `Over ${count(s.windows)} starts from ${datesIn(s.first)} to ${datesIn(s.last)}, ${x} ended ` +
    `above ${inline(y)} in ${percent(s.p_win)} of them; the median gap, ${inline(x)} less ` +
    `${inline(y)}, is ${signedBoth(s.median_difference_real, s.median_difference)}.`
  );
}

/** Compare, simulated worlds: how often the first option won, and the median gap. */
export function simulationStory(result: SimulationResult, [x, y]: [string, string]): string {
  return (
    `In ${count(result.runs)} worlds, ${x} ended above ${inline(y)} in ${percent(result.p_win)} ` +
    `of them; the median gap, ${inline(x)} less ${inline(y)}, is ` +
    `${signedBoth(result.median_difference_real, result.median_difference)}.`
  );
}

/** Withdraw, one history: did the money last, and what is left. */
export function withdrawStory(result: WithdrawResult, fixed: boolean): string {
  const s = result.summary;
  const first = result.rows[1]?.net ?? 0;
  const taken = fixed
    ? `${shekels(first)} a month, net,`
    : `Withdrawals starting at ${shekels(first)} a month, net,`;
  const left = `${both(s.balance_real, s.balance)} is left`;
  if (s.depleted_month === null) {
    const short = s.short_months === 0 ? '' : ` (${span(s.short_months)} of them not paid in full)`;
    return `${taken} lasted all ${span(result.months)}${short}, and ${left}.`;
  }
  return (
    `${taken} ran out on ${datesIn(s.depleted_on ?? '')}: ${span(s.months_paid)} of the ` +
    `${span(result.months)} were paid in full.`
  );
}

/**
 * Withdraw, every start or simulated world: how often the money lasted, and the median left.
 * `lasts` and `leftReal` are the entered cost share's (the cards' middle bound, or the lots').
 */
export function withdrawManyStory(
  result: WithdrawManyResult,
  lasts: number,
  leftReal: number,
): string {
  const noun = result.method === 'windows' ? 'starts' : 'worlds';
  return (
    `Over ${count(result.count)} ${noun}, the money lasted all ${span(result.months)} in ` +
    `${percent(lasts)} of them; the median left is ${shekels(leftReal)} real, ` +
    `${percent(leftReal / result.start_worth)} of the start.`
  );
}

/** Equity, one plan: what every lot is worth after its tax, against the same shekels in the index. */
export function equityStory(plan: EquityPlan, name: string): string {
  const s = plan.summary;
  const paid = name === 'RSU' ? '' : `, from ${shekels(s.contributed - s.refunded)} put in`;
  return (
    `The ${name} lots are worth ${shekels(s.net)} after ${shekels(s.tax)} of tax${paid}; ` +
    `the same shekels in ${plan.index_symbol} would be ${shekels(s.index_net)}.`
  );
}

/** Equity, every start or world: how often diversifying beat holding, and the medians. */
export function equityWorldsStory(result: EquityWorlds, real: boolean): string {
  const noun = result.mode === 'history' ? 'starts' : 'worlds';
  const stats = (way: EquityWorlds['hold']) => (real ? way.stats_real : way.stats);
  return (
    `After ${count(result.years.length)} years, diversifying ended above holding in ` +
    `${percent(real ? result.won_real : result.won)} of ${count(result.count)} ${noun}: a median ` +
    `${shekels(stats(result.diversify).median)} against ${shekels(stats(result.hold).median)}` +
    `${real ? ', real' : ''}.`
  );
}
