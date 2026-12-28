import type {
  HindsightAction,
  HindsightResult,
  HindsightSide,
  HindsightStep,
} from '../../api/hindsight.ts';
import { datesIn, formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import type { WaterfallRow } from '../plannerCharts.ts';
import { percent, plainPercent, shekels } from '../plannerFormat.ts';

/** What the Hindsight tab's tables say (MX3a): the words and the rows, with no layout. */

const STEPS: Record<HindsightStep['key'], string> = {
  price: 'Prices',
  dollar: 'The dollar',
  dividends: 'Dividends',
  cash: 'What cash earned',
  deposit_fee: 'Deposit fees',
  commission: 'Commissions',
  conversion: 'Currency conversion',
  management: 'Management fee',
  monthly: 'Account fee',
  dividend_tax: 'Dividend tax',
  gains_tax: 'Capital-gains tax',
  set_off: 'Tax the losses saved',
  surtax: 'Surtax',
};

/** The way from the money put in to the final sum, a row a step that moved something. */
export const wayRows = (steps: readonly HindsightStep[], side: HindsightSide): WaterfallRow[] => [
  { label: 'Put in', amounts: [side.deposited], total: true },
  ...steps
    .filter((s) => Math.abs(s.amount) >= 0.005)
    .map((s) => ({
      label: STEPS[s.key],
      amounts: [s.amount],
      tone: s.amount > 0 ? ('gain' as const) : ('loss' as const),
    })),
  { label: 'The final sum, net', amounts: [side.final], total: true },
];

/** A number of days as a person says it: years from a year on, else days. */
export const held = (days: number | null) =>
  days === null
    ? '—'
    : days >= 365
      ? `${format(days / 365.25, 'number')} years`
      : `${format(Math.round(days), 'count')} days`;

const year = (y: HindsightSide['best_year']) =>
  y == null ? '—' : `${percent(y.change)} (${String(y.year)})`;

export interface Measure {
  label: string;
  text: (side: HindsightSide) => string;
  note?: string;
}

/** The final numbers, a row each, for the best route and what stands beside it. */
export const MEASURES: Measure[] = [
  { label: 'Final sum, net', text: (s) => shekels(s.final) },
  { label: 'Net profit', text: (s) => shekels(s.profit) },
  {
    label: 'Times the money put in',
    text: (s) => format(s.final / s.deposited, 'number'),
  },
  {
    label: 'Yearly return, net',
    text: (s) => percent(s.yearly),
    note: 'The one fixed yearly return that leaves the same sum on the same deposits',
  },
  { label: 'Yearly return, net, real', text: (s) => percent(s.yearly_real), note: 'After the CPI' },
  { label: 'Yearly return, before tax', text: (s) => percent(s.yearly_before_tax) },
  { label: 'Yearly return, before costs and tax', text: (s) => percent(s.yearly_before_costs) },
  {
    label: 'Time-weighted return a year',
    text: (s) => percent(s.weighted),
    note: 'Leaves out how much was put in and when',
  },
  {
    label: 'Final sum, real',
    text: (s) => shekels(s.real),
    note: 'In shekels of the first deposit’s day',
  },
  {
    label: 'Final sum, before tax',
    text: (s) => shekels(s.before_tax),
    note: 'The taxes added back; not the plan run again without them',
  },
  { label: 'Taxes', text: (s) => shekels(s.taxes) },
  { label: 'Fees and commissions', text: (s) => shekels(s.costs) },
  {
    label: 'Deepest fall',
    text: (s) => (s.fall === null ? '—' : plainPercent(s.fall.share)),
    note: 'Of one shekel’s growth, so a deposit does not hide it',
  },
  {
    label: 'It fell',
    text: (s) =>
      s.fall === null ? '—' : `${formatDay(s.fall.peak)} to ${formatDay(s.fall.bottom)}`,
  },
  {
    label: 'Made up on',
    text: (s) =>
      s.fall === null ? '—' : s.fall.over === null ? 'Not yet' : formatDay(s.fall.over),
  },
  { label: 'Best year', text: (s) => year(s.best_year), note: 'Of the whole calendar years' },
  { label: 'Worst year', text: (s) => year(s.worst_year), note: 'Of the whole calendar years' },
  {
    label: 'Months with a gain',
    text: (s) => (s.months_up === null ? '—' : plainPercent(s.months_up)),
  },
  { label: 'Purchases', text: (s) => format(s.purchases, 'count') },
  { label: 'Sales', text: (s) => format(s.sales, 'count') },
  { label: 'A stock was held', text: (s) => held(s.days_held), note: 'By the money put in it' },
  { label: 'Time in cash', text: (s) => plainPercent(s.in_cash), note: 'By the money' },
  {
    label: 'Made the most',
    text: (s) =>
      s.best_symbol === null || s.best_share === null
        ? '—'
        : `${s.best_symbol}, ${plainPercent(s.best_share)} of it`,
  },
];

/** What was done, in words. */
export function what(a: HindsightAction): string {
  switch (a.kind) {
    case 'deposit':
      return 'Deposit';
    case 'buy':
      return 'Buy';
    case 'sell':
      return 'Sell';
    case 'to_cash':
      return a.until == null ? 'To cash' : `To cash until ${formatDay(a.until)}`;
    case 'from_cash':
      return 'From cash';
    case 'stayed':
      return 'Stayed in cash';
    case 'kept':
      return 'Kept';
  }
}

export type Kinds = 'all' | 'deposits' | 'buys' | 'sales' | 'cash';
const OF: Record<Exclude<Kinds, 'all'>, readonly HindsightAction['kind'][]> = {
  deposits: ['deposit'],
  buys: ['buy'],
  sales: ['sell'],
  cash: ['to_cash', 'from_cash', 'stayed'],
};

/** The rows the filters leave. */
export const shown = (
  rows: readonly HindsightAction[],
  { kinds, name, kept }: { kinds: Kinds; name: string; kept: boolean },
) =>
  rows.filter(
    (a) =>
      (kept || a.kind !== 'kept') &&
      (kinds === 'all' || OF[kinds].includes(a.kind) || (kept && a.kind === 'kept')) &&
      (name === '' || a.symbols.includes(name)),
  );

/** A row as the file has it: every number as the run gave it. */
export const fileRow = (a: HindsightAction) => ({
  date: a.date,
  action: a.kind,
  stock: a.symbols.join(' '),
  units: a.units ?? null,
  price: a.price ?? null,
  usd_ils: a.rate ?? null,
  amount: a.amount ?? null,
  costs: a.costs,
  tax: a.tax,
  net_profit: a.profit ?? null,
  until: a.until ?? null,
  cash_after: a.cash,
  net_after: a.net,
  best_meanwhile: a.instead?.symbol ?? null,
  best_meanwhile_change: a.instead?.change ?? null,
});
export const FILE_FIELDS = [
  'date',
  'action',
  'stock',
  'units',
  'price',
  'usd_ils',
  'amount',
  'costs',
  'tax',
  'net_profit',
  'until',
  'cash_after',
  'net_after',
  'best_meanwhile',
  'best_meanwhile_change',
] as const;

type Answer = Pick<HindsightResult, 'answer' | 'weights'>;

/** What the answer is called: the best route, or the weights, found or typed (MX4). */
export const answerName = ({ answer, weights }: Answer) =>
  answer === 'given' ? 'Your weights' : weights === null ? 'Best route' : 'Best weights';

export const NO_LIMIT = 'No limit';
/** The same plan without its limits; for the best days, the one on the calendar. */
export const withoutName = (months: number | undefined) =>
  months === undefined || months === 0
    ? NO_LIMIT
    : `Every ${months === 1 ? 'month' : `${format(months, 'count')} months`}`;

/** The tab's answer in one sentence. */
export function hindsightStory({
  first,
  end,
  route,
  ...answer
}: Answer & Pick<HindsightResult, 'first' | 'end' | 'route'>): string {
  const name = {
    'Best route': 'the best route leaves',
    'Best weights': 'the best fixed weights found leave',
    'Your weights': 'your weights leave',
  }[answerName(answer)];
  const rate =
    route.yearly === null
      ? ''
      : `: the same as a fixed ${percent(route.yearly)} a year on them, net`;
  return datesIn(
    `From ${first} to ${end}, ${name} ${shekels(route.real)} real ` +
      `(${shekels(route.final)}) after every cost and tax, from ${shekels(route.deposited)} put in${rate}.`,
  );
}

/** How sure "the most" is. */
export function certainty({
  answer,
  bound,
  weights,
  route: { final },
}: Pick<HindsightResult, 'answer' | 'bound' | 'weights' | 'route'>): string {
  if (answer === 'exact') return 'Exact: no other plan under these limits leaves more.';
  if (answer === 'given') return 'Your own weights: nothing was searched.';
  if (weights !== null) {
    return 'The best mix found, by moving parts of it while that leaves more. It is no proof that no other mix leaves more.';
  }
  if (bound === null) {
    return 'With whole shares another route may leave more than this one: there is no bound on it.';
  }
  return (
    `No plan under these limits leaves more than ${shekels(bound)}, ` +
    `${percent(bound / final - 1)} above this one.`
  );
}
