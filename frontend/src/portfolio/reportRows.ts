import type { LedgerAccount, LedgerMonthReport, LedgerTransaction } from '../api/ledger.ts';
import { shiftMonth } from '../components/lessonsView.ts';

/** The rows of every table of the monthly report together (DH8), so that it ends by its third
 *  page: `e2e/month-report.spec.ts` prints the fullest one. */
export const ROWS = 112;
/** The rows a cut table keeps at least. */
const LEAST = 10;
/** The goals and the warnings on paper; the others are only counted. */
export const GOALS = 10;
export const WARNINGS = 8;

/** How many holdings and transactions are on paper: all, or, past the three pages' room beside
 *  `others` rows, the largest holdings and then the first transactions. */
export function fit(holdings: number, transactions: number, others: number) {
  const room = Math.max(ROWS - others, 2 * LEAST);
  const held = Math.min(holdings, room - Math.min(transactions, LEAST));
  return { holdings: held, transactions: Math.min(transactions, room - held) };
}

/** The months from the first transaction's to today's, the newest first. A Model portfolio is only
 *  in its own report. */
export function monthsOf(
  transactions: readonly Pick<LedgerTransaction, 'day' | 'account_id'>[],
  accounts: readonly LedgerAccount[],
  account: number | null,
  today: string,
): string[] {
  const own = new Set(
    accounts
      .filter((a) => (account === null ? a.kind !== 'model' : a.id === account))
      .map((a) => a.id),
  );
  const first = transactions
    .filter((t) => own.has(t.account_id))
    .reduce((day, t) => (t.day < day ? t.day : day), '9999')
    .slice(0, 7);
  const out: string[] = [];
  for (let m = today.slice(0, 7); m >= first; m = shiftMonth(m, -1)) out.push(m);
  return out;
}

export type MonthLine = LedgerMonthReport['lines'][number];

/** The first `count` of the month's lines on paper: its holdings and funds by their value at its
 *  end, those sold in it after them, then the cash and the costs, which are never cut. */
export function linesOf(lines: readonly MonthLine[], count: number): MonthLine[] {
  const own = lines.filter((c) => c.kind === 'holding' || c.kind === 'fund');
  const rest = lines.filter((c) => !own.includes(c));
  return [...own.toSorted((a, b) => b.value - a.value).slice(0, count - rest.length), ...rest];
}
