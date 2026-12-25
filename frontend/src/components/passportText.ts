import type { Passport, PassportTest } from '../api/leaderboard.ts';
import { format, formatFraction } from './formatNumber.ts';

/** Each test of a robustness check (BT3, ADR 0261): its name, and what it changes. */
export const PASSPORT_TESTS: Record<PassportTest['id'], readonly [string, string]> = {
  costs: ['Costs doubled', 'Commission, slippage and borrow, each twice what the run paid'],
  late: ['A bar late', 'Every decision acts one bar later'],
  numbers: ['Its numbers moved', 'Each number by 10, 25 and 50% down and up, one at a time'],
  start: [
    'A later start',
    'Its windows, or the days a portfolio trades on, a quarter, a half and three quarters of a period later',
  ],
  best_part: ['Without its best part', 'The best quarter of its days taken out'],
  shuffled: [
    'Against shuffled prices',
    'The same trading on copies of the prices with their days in another order: a real trend is not there',
  ],
};

const passed = (p: Passport) => p.tests.filter((t) => t.passed === true).length;
const ran = (p: Passport) => p.tests.filter((t) => t.passed !== null).length;

/** "5 of 6": the tests passed, of those that could run. */
export const passportScore = (p: Passport | null | undefined): string | null =>
  p ? `${format(passed(p), 'count')} of ${format(ran(p), 'count')}` : null;

export const passportText = (p: Passport | null | undefined): string => {
  const score = passportScore(p);
  return score === null ? 'Robustness not checked' : `Robustness: passed ${score} tests`;
};

/** What to know before an account starts on `models` (the user's decision: a warning to tick, not
 *  a block); a model that passed every test that could run has none. */
export const passportWarnings = (
  models: readonly { name: string; passport: Passport | null }[],
): string[] => models.map((m) => warningOf(m.name, m.passport)).filter((w) => w !== null);

/** Why a start waits: `warnings` not ticked yet (`seen`: the ones that were). */
export const unseen = (warnings: readonly string[], seen: string): string | null =>
  warnings.length === 0 || seen === warnings.join() ? null : 'Tick the robustness warning first.';

function warningOf(name: string, p: Passport | null): string | null {
  if (!p) {
    return `${name}: its robustness was not checked. Check it on its row in the Leaderboard.`;
  }
  const failed = p.tests.filter((t) => t.passed === false).map((t) => PASSPORT_TESTS[t.id][0]);
  return failed.length === 0
    ? null
    : `${name}: it passed ${passportScore(p) ?? ''} robustness tests. Failed: ${failed.join(', ').toLowerCase()}.`;
}

/** A test's numbers in words: the median and the worst run's share of the Sharpe. */
export function testResult(t: PassportTest): string {
  if (t.passed === null) return `Not run: ${t.why ?? ''}`;
  if (t.id === 'shuffled') {
    return `Its Sharpe is above ${formatFraction(t.beaten)} of ${format(t.runs, 'count')} copies (95% needed)`;
  }
  const kept = `${formatFraction(t.kept)} of its Sharpe left`;
  return t.runs === 1
    ? kept
    : `${kept} in the middle one of ${format(t.runs, 'count')} runs, ${formatFraction(t.worst)} in the worst`;
}
