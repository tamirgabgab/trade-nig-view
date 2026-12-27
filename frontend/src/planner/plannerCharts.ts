import type { BreakevenMap, WaterfallStep } from '../api/planner.ts';
import { niceTicks } from '../components/plotScale.ts';
import styles from './Planner.module.css';
import type { PlannerProblem } from './plannerProblem.tsx';

/** The helpers of TY8's and TY9's charts: the fan, the odds, the scatter, the waterfall and the
 *  breakeven map. */

/** An option's colour and its legend key, by its place A to D. */
export const INKS = [styles.ink1, styles.ink2, styles.ink3, styles.ink4];
export const KEYS = [styles.key1, styles.key2, styles.key3, styles.key4];

export const DAY_MS = 86_400_000;
/** An ISO day as its number since 1970, a day axis' unit. */
export const dayOf = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / DAY_MS;

/** The years axis of a fan's months, with whole years as ticks (the window's ends inside one). */
export function yearTicks(from: number, to: number, zoomed: boolean): number[] {
  const whole = niceTicks(from, to, 6).filter((year) => Number.isInteger(year));
  return zoomed && whole.length < 2 ? [from, to] : whole;
}

export type Values = 'real' | 'nominal';
export type Detail = 'detailed' | 'grouped';
export interface WaterfallRow {
  label: string;
  /** Each option's amount, A first. */
  amounts: number[];
  /** Where it stands, drawn from zero, and not a step. */
  total?: boolean;
  /** A step's own colour in place of its series'. */
  tone?: 'gain' | 'loss' | 'a2' | 'b2';
}

/** The steps shown: each step, or the steps of a group added up, in their order; a step that is
 *  exactly zero for every option in these values is left out (it moves nothing). */
export function waterfallRows(
  steps: readonly WaterfallStep[],
  values: Values,
  detail: Detail,
): WaterfallRow[] {
  const rows: WaterfallRow[] = [];
  for (const step of steps) {
    const label = detail === 'detailed' ? step.label : step.group;
    const amounts = step[values];
    const row = detail === 'grouped' ? rows.find((r) => r.label === label) : undefined;
    if (row === undefined) rows.push({ label, amounts: [...amounts] });
    else row.amounts = row.amounts.map((v, o) => v + (amounts[o] ?? 0));
  }
  return rows.filter((row) => row.amounts.some((v) => v !== 0));
}

/** What the points can be coloured by: its id, name, a value a point (null: none) and its text. */
export type ScatterColour = readonly [
  id: string,
  name: string,
  values: readonly (number | null)[],
  format: (value: number) => string,
];

/** The quartiles of `values` (nulls left out): the colour steps' upper edges below the last. */
export function quartiles(values: readonly (number | null)[]): number[] {
  const known = values.filter((v): v is number => v !== null).sort((p, q) => p - q);
  return [0.25, 0.5, 0.75].map((q) => known[Math.floor(q * (known.length - 1))] ?? 0);
}

/** A value's colour step, 0 to 3, by the quartiles. */
export const step = (value: number, edges: readonly number[]) =>
  edges.filter((edge) => value > edge).length;

/** The diverging scale's four steps a side, faint to strong; the blue one is the scatter's too. */
export const A_STEPS = [styles.a1, styles.a2, styles.a3, styles.a4];
export const B_STEPS = [styles.b1, styles.b2, styles.b3, styles.b4];

type Cell = BreakevenMap['cells'][number][number];

/** What a cell compares: the objective when it is not the end value (always real), else the end
 *  value in `values`. */
export const cellValue = (map: BreakevenMap, cell: NonNullable<Cell>, values: Values) =>
  map.objective === 'end_value' ? cell[values] : (cell.objective ?? cell.real);

/** A difference's colour: grey at zero, else four equal steps of the larger difference's side. */
export function shadeOf(value: number, largest: number): string | undefined {
  if (value === 0 || largest <= 0) return styles.even;
  const k = Math.min(Math.ceil((Math.abs(value) / largest) * 4), 4) - 1;
  return (value > 0 ? A_STEPS : B_STEPS)[k];
}

/** The A = B line as polylines: a row without an equal point breaks it. */
export function lineParts(line: readonly (number | null)[], rows: readonly number[]) {
  const parts: [number, number][][] = [[]];
  line.forEach((a, r) => {
    if (a === null) parts.push([]);
    else parts.at(-1)?.push([a, rows[r] ?? 0]);
  });
  return parts.filter((part) => part.length > 0);
}

/** A click on the scatter: the point shown, the reason its paths failed, and the click. */
export interface ScatterPick {
  picked: number | null;
  error: PlannerProblem | null;
  onPick: (index: number) => void;
}

/** The scatter's points: each realization's two scores (or real end values), what can colour
 *  them, and a point's name. */
export interface ScatterPoints {
  x: readonly number[];
  y: readonly number[];
  colours: readonly ScatterColour[];
  item: (index: number) => string;
}

/** No click handled: the scatter shows its points only. */
export const NO_PICK: ScatterPick = { picked: null, error: null, onPick: () => undefined };
