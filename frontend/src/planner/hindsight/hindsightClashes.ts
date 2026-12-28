import { format } from '../../components/formatNumber.ts';
import {
  MANY_STOCKS,
  type HindsightForm,
  type HindsightLimits,
} from '../../store/hindsightStore.ts';
import { percent } from '../plannerFormat.ts';

/** The limits two of which may not go together (MX4), as `CLASHES` of the backend's
 *  `app/hindsight/search.py`: the server refuses what these would let through. */
export type Limit =
  | 'switches'
  | 'stocks'
  | 'standing'
  | 'apart'
  | 'invested'
  | 'holding'
  | 'range'
  | 'least'
  | 'kept'
  | 'shares';

const WHOLE = 'A switch moves the whole account';
const APART = 'The best days are searched with all the money in one stock';
const SHARES = 'The weights already say where the money is';

const CLASHES: readonly (readonly [Limit, Limit, string])[] = [
  ['switches', 'range', `${WHOLE}, so the money cannot be split`],
  ['switches', 'kept', `${WHOLE}, so the money cannot be split`],
  ['switches', 'shares', `${WHOLE}, so the money cannot be split`],
  ['switches', 'stocks', 'The number of switches already limits the stocks'],
  ['switches', 'standing', `${WHOLE}, and a standing order adds to one stock`],
  ['switches', 'apart', 'The days already limit the switches'],
  ['switches', 'invested', `${WHOLE}, and one of them may be to cash`],
  ['switches', 'holding', `${WHOLE}, whenever each part of it was bought`],
  ['stocks', 'kept', 'A range of the whole account is not searched by groups of stocks'],
  ['stocks', 'shares', SHARES],
  ['stocks', 'least', 'A stock that must be in every purchase is one of the few'],
  ['stocks', 'invested', 'A few stocks are chosen by what each leaves, cash beside them'],
  ['stocks', 'standing', 'A standing order is searched over all the stocks'],
  ['stocks', 'apart', 'The best days are searched over all the stocks'],
  ['standing', 'range', 'A standing order buys one stock'],
  ['standing', 'kept', 'A standing order buys one stock'],
  ['standing', 'shares', 'A standing order buys one stock'],
  ['standing', 'apart', 'A standing order buys on every deposit’s day'],
  ['standing', 'invested', 'A standing order may wait in cash'],
  ['apart', 'range', APART],
  ['apart', 'kept', APART],
  ['apart', 'shares', APART],
  ['apart', 'invested', 'The money waits in cash for the best days'],
  ['apart', 'holding', 'A stock is held from one day of trade to another'],
  ['shares', 'invested', SHARES],
  ['shares', 'holding', 'The weights say when a stock is sold'],
  ['kept', 'holding', 'The range says when a stock is sold'],
];

/** The limits that say how much of each stock. */
const WEIGHTS: ReadonlySet<Limit> = new Set(['range', 'least', 'kept', 'shares']);

/** What to change for a limit that is on to be off. */
const CHANGE: Record<Limit, string> = {
  switches: 'untick “Limit the switches”',
  stocks: 'put “Different stocks at most” at 0',
  standing: 'let the money between two decisions wait in cash',
  apart: 'decide on a calendar',
  invested: 'untick “Always invested”',
  holding: 'put both holding times at 0',
  range: 'put all the money in the best stock',
  least: 'put every “at least” at 0',
  kept: 'keep the range by each purchase',
  shares: 'put all the money in the best stock',
};

export function limitsOn({ limits, stocks }: HindsightForm): ReadonlySet<Limit> {
  const { split, keep } = limits;
  const on: [Limit, boolean][] = [
    ['switches', limits.capped],
    ['stocks', limits.stocks > 0],
    ['standing', limits.standing],
    ['apart', limits.bestDays],
    ['invested', limits.invested],
    ['holding', limits.least > 0 || limits.most > 0],
    ['range', split === 'range' && keep !== 'always'],
    ['least', split === 'range' && stocks.some((s) => (s.least ?? limits.leastShare) > 0)],
    ['kept', split === 'range' && keep === 'always'],
    ['shares', split === 'fixed' || split === 'best'],
  ];
  return new Set(on.filter(([, there]) => there).map(([name]) => name));
}

/** Two limits that are on and do not go together: only by a form that was left so. */
export function clash(form: HindsightForm): string | null {
  const on = limitsOn(form);
  const found = CLASHES.find(([one, other]) => on.has(one) && on.has(other));
  return found === undefined ? null : `${found[2]}: change one of the two limits.`;
}

/** Why `limit` cannot be used with the others that are on, and what to change; null: it can. */
export function blocked(form: HindsightForm, limit: Limit): string | null {
  if (WEIGHTS.has(limit) && form.stocks.length > MANY_STOCKS)
    return `Weights are for at most ${format(MANY_STOCKS, 'count')} stocks. To change this, remove some of them.`;
  const on = limitsOn(form);
  for (const [one, other, why] of CLASHES) {
    const against = one === limit ? other : other === limit ? one : null;
    if (against !== null && on.has(against)) return `${why}. To change this, ${CHANGE[against]}.`;
  }
  return null;
}

/** The limit a way to split the money is. */
export const limitOf = (
  split: HindsightLimits['split'],
  keep: HindsightLimits['keep'],
): Limit | null =>
  split === 'one' ? null : split !== 'range' ? 'shares' : keep === 'always' ? 'kept' : 'range';

const months = (n: number) => `${format(n, 'count')} month${n === 1 ? '' : 's'}`;
const pct = (value: number) => percent(value / 100);

/** The limits that are on, in words; empty: none. */
export function limitsText({ limits }: HindsightForm): string {
  const { split, leastShare, mostShare } = limits;
  const range = `${pct(leastShare)} to ${pct(mostShare)}`;
  return [
    ...(split === 'range'
      ? [`each stock ${range} of ${limits.keep === 'always' ? 'the account' : 'a purchase'}`]
      : split === 'fixed'
        ? ['your own weights']
        : split === 'best'
          ? [`the best fixed weights, each ${range}`]
          : []),
    ...(limits.capped
      ? [`at most ${format(limits.switches, 'count')} switch${limits.switches === 1 ? '' : 'es'}`]
      : []),
    ...(limits.stocks > 0
      ? [`at most ${format(limits.stocks, 'count')} stock${limits.stocks === 1 ? '' : 's'}`]
      : []),
    ...(limits.invested ? ['always invested'] : []),
    ...(limits.least > 0 ? [`held at least ${months(limits.least)}`] : []),
    ...(limits.most > 0 ? [`held at most ${months(limits.most)}`] : []),
  ].join(', ');
}
