import {
  ratesPath,
  runScenario,
  type BettermentSpec,
  type RatesPoint,
  type ScenarioRequest,
  type ScenarioResult,
  type TaxBracket,
} from '../api/planner.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { toHomeRequest, type HomeForm } from '../store/plannerHomeStore.ts';
import { toObjective, type Objective } from './objective.ts';
import {
  slotsOf,
  SLOTS,
  toRequest,
  type OptionContents,
  type PlannerForm,
  type Slot,
} from '../store/plannerStore.ts';

export interface HomeTaxes {
  purchase: TaxBracket[];
  betterment: BettermentSpec;
}

/** The options as their tabs hold them, and what each one contains. */
export interface ComparedOptions {
  market: Record<Slot, PlannerForm>;
  home: Record<Slot, HomeForm>;
  taxes: Record<Slot, HomeTaxes>;
  contents: Record<Slot, OptionContents>;
  /** How many options are compared, A to D (TY7). */
  count: number;
  /** The two options whose pairwise studies run: the response's x and y. */
  pair: [Slot, Slot];
  /** Off an apartment's value in a forced sale, in %. */
  discount: number;
  objective: Objective;
}

/**
 * The comparison of options A (x), B (y) and C and D (more), with the pair whose studies run. An
 * option always holds its own Market tab's mix, where the money it has to match is invested; its
 * apartment and its own deposits only when it contains them. Each apartment is sold on its own
 * "Sold on"; the comparison ends on the latest sale (an earlier one's money waits in its option's
 * mix), or on option A's market end without an apartment. The inflation is the planner's one.
 */
export function toScenario(options: ComparedOptions): ScenarioRequest {
  const { market, home, taxes, contents, count, pair, discount, objective } = options;
  const build = (slot: Slot) => {
    const account = toRequest(market[slot]);
    const { end, inflation, ...apartment } = toHomeRequest(
      home[slot],
      market[slot].inflation,
      taxes[slot],
    );
    const option: ScenarioRequest['x'] = {
      ...(contents[slot].home ? { home: apartment, sold_on: end } : {}),
      market: {
        assets: account.assets,
        use_fx: account.use_fx,
        ...(account.fx_source != null && { fx_source: account.fx_source }),
        fees: account.fees,
        taxes: account.taxes,
        fill: account.fill,
        ...(contents[slot].deposits
          ? { deposits: account.deposits ?? [], recurring: account.recurring ?? [] }
          : {}),
      },
    };
    return { option, end: contents[slot].home ? end : null, inflation };
  };
  const [a, b] = [build('a'), build('b')];
  const more = slotsOf(count).slice(2).map(build);
  // 'YYYY-MM-DD' strings sort as dates.
  const sales = [a, b, ...more]
    .map((o) => o.end)
    .filter((end): end is string => end !== null)
    .sort();
  return {
    x: a.option,
    y: b.option,
    more: more.map((o) => o.option),
    pair: [SLOTS.indexOf(pair[0]), SLOTS.indexOf(pair[1])],
    end: sales.at(-1) ?? market.a.end,
    inflation: a.inflation,
    forced_discount_pct: discount,
    objective: toObjective(objective),
  };
}

/** What the results call the options: by what each contains, lettered when two are alike. */
export function optionNames(contents: Record<Slot, OptionContents>, count = 2): string[] {
  const name = ({ home, deposits }: OptionContents) =>
    home ? (deposits ? 'Apartment and account' : 'Apartment') : 'Market';
  const slots = slotsOf(count);
  const names = slots.map((slot) => name(contents[slot]));
  return names.map((each, i) =>
    names.filter((n) => n === each).length > 1
      ? `${each} ${(slots[i] ?? 'a').toUpperCase()}`
      : each,
  );
}

/** The comparison without its rate and inflation scenario, and the scenario's path. */
export interface ScenarioEffect {
  without: ScenarioResult;
  path: RatesPoint[];
}

/**
 * With a rate and inflation scenario on, the same comparison on the index and the rates chosen
 * without it, and the scenario's path beside history's over the comparison's dates (null: no
 * scenario).
 */
export async function scenarioEffect(
  request: ScenarioRequest,
  result: ScenarioResult,
): Promise<ScenarioEffect | null> {
  const inflation = request.inflation;
  if (!inflation.scenario) return null;
  const [without, path] = await Promise.all([
    runScenario({ ...request, inflation: { ...inflation, scenario: null } }),
    ratesPath({ start: result.start, end: result.end, inflation }),
  ]);
  return { without, path };
}

const shekels = (value: number) => format(value, 'money', { currency: '₪' });

/** One line of what an option holds (UX7): its apartment, its own deposits and its mix. */
export function optionSummary(holds: OptionContents, market: PlannerForm, home: HomeForm): string {
  const parts: string[] = [];
  if (holds.home) {
    const tracks =
      home.tracks.length === 1 ? '1 track' : `${format(home.tracks.length, 'count')} tracks`;
    parts.push(
      `an apartment of ${shekels(home.price)} with ${shekels(home.equity)} down and ${tracks}, ` +
        `${formatDay(home.start)} to ${formatDay(home.end)}`,
    );
  }
  if (holds.deposits) {
    const count = market.deposits.length + market.recurring.length;
    parts.push(count === 1 ? 'its own deposit' : `its own ${format(count, 'count')} deposits`);
  }
  const total = market.assets.reduce((sum, a) => sum + a.weight, 0);
  const mix = market.assets
    .map((a) => `${a.symbol} ${format(total > 0 ? (a.weight / total) * 100 : 0, 'percent')}`)
    .join(', ');
  return [...parts, `the mix ${mix === '' ? 'empty' : mix}`].join('; ');
}

/** The inputs in money, by the end of their path: the user's own (Hide amounts, QW5). */
const MONEY =
  /› (?:amount|price|equity|monthly|ceiling|lawyer|renovation|insurance|early repayment|up_to)$/;

/** An input's value as a line of text: numbers, dates and switches as the app shows them. */
function shownValue(input: string, value: unknown): string {
  if (typeof value === 'number')
    return format(value, Number.isInteger(value) ? 'count' : 'number', {
      yours: MONEY.test(input),
    });
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value === 'string')
    return /^\d{4}-\d{2}-\d{2}$/.test(value) ? formatDay(value) : value;
  return '—'; // null: an input left empty
}

/** "dividendYield" -> "dividend yield"; a list's index counts from 1. */
const words = (key: string) =>
  /^\d+$/.test(key)
    ? format(Number(key) + 1, 'count')
    : key.replace(/([A-Z])/g, ' $1').toLowerCase();

/** Every leaf of a form, by its path. */
function leaves(value: unknown, path: string[], out: Map<string, unknown>): Map<string, unknown> {
  if (value !== null && typeof value === 'object') {
    for (const [key, inner] of Object.entries(value)) leaves(inner, [...path, words(key)], out);
  } else out.set(path.join(' › '), value);
  return out;
}

/** An input whose value differs between two options: its name and each option's value. */
export interface Difference {
  input: string;
  a: string;
  b: string;
}

/**
 * The inputs option `y`'s tabs hold otherwise than option `x`'s (UX7). The inflation is left
 * out: a comparison runs on option A's.
 */
export function differences(
  market: Record<Slot, PlannerForm>,
  home: Record<Slot, HomeForm>,
  [x, y]: [Slot, Slot],
): Difference[] {
  const of = (slot: Slot) =>
    leaves({ market: { ...market[slot], inflation: null }, apartment: home[slot] }, [], new Map());
  const [a, b] = [of(x), of(y)];
  const inputs = [...new Set([...a.keys(), ...b.keys()])];
  return inputs
    .filter((input) => JSON.stringify(a.get(input)) !== JSON.stringify(b.get(input)))
    .map((input) => ({
      input,
      a: shownValue(input, a.get(input)),
      b: shownValue(input, b.get(input)),
    }));
}
