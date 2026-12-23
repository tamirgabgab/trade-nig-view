import type { LedgerBroken, LedgerTheses } from '../api/ledger.ts';
import { format, plural } from '../components/formatNumber.ts';

const pct = (v: number) => format(v, 'percent');
const count = (v: number) => format(v, 'count');

interface RuleText {
  label: string;
  /** Its limit's; undefined: the rule has none. */
  unit?: '%' | 'days' | 'buys';
  /** What broke it. */
  broke: (number: number, limit: number) => string;
}

/** The user's own rules (RM9, `app.ledger.rules`) in words. */
export const RULE_TEXTS: Record<LedgerBroken['rule'], RuleText> = {
  weight: {
    label: 'Largest share of a security after buying it',
    unit: '%',
    broke: (n, l) => `${pct(n)} of the portfolio after the buy (at most ${pct(l)})`,
  },
  pace: {
    label: 'Most buys in a month',
    unit: 'buys',
    broke: (n, l) => `Buy number ${count(n)} of its month (at most ${count(l)})`,
  },
  held: {
    label: 'Fewest days held before a sale',
    unit: 'days',
    broke: (n, l) => `Held ${plural(n, 'day')} (at least ${count(l)})`,
  },
  back: {
    label: 'Days to wait before buying back what was sold',
    unit: 'days',
    broke: (n, l) => `Bought back after ${plural(n, 'day')} (more than ${count(l)})`,
  },
  thesis: {
    label: 'A thesis written by the day of a buy',
    broke: () => 'No thesis by the day of the buy',
  },
  fee: {
    label: 'Largest commission, of the trade',
    unit: '%',
    broke: (n, l) => `Commission of ${pct(n)} of the trade (at most ${pct(l)})`,
  },
  rise: {
    label: 'Largest rise in the month before a buy',
    unit: '%',
    broke: (n, l) => `Up ${pct(n)} in the month before (at most ${pct(l)})`,
  },
  fall: {
    label: 'Largest fall of SPY in the month before a sale',
    unit: '%',
    broke: (n, l) => `SPY fell ${pct(n)} in the month before (at most ${pct(l)})`,
  },
};

export const brokeText = (b: Pick<LedgerBroken, 'rule' | 'number' | 'limit'>) =>
  RULE_TEXTS[b.rule].broke(b.number, b.limit);

/** The thesis of a symbol as typed, the newest version first; empty: none written. */
export const thesisOf = (theses: LedgerTheses | undefined, symbol: string) =>
  theses?.symbols.find((s) => s.symbol === symbol.trim().toUpperCase())?.versions ?? [];
