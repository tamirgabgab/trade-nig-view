import type { GoalResult, ScenarioResult } from '../api/planner.ts';

type Ranges = ScenarioResult['breakeven']['solved'][number]['ranges'];
/** Every value of an input the two options are equal at, and who leads on each stretch of it. */
export interface Solved {
  solutions: readonly number[];
  ranges: Ranges;
}

/** Every value the two are equal at, in one line: `6.86% or 9.10% a year`, or that there is none. */
export function equalAt(
  { solutions, ranges }: Solved,
  show: (value: number) => string,
  unit = '',
): string {
  if (solutions.length > 0) return `${solutions.map(show).join(' or ')} ${unit}`.trim();
  return ranges.length > 0 && ranges.every((r) => r.leader === null)
    ? 'Equal at every value'
    : 'None in range';
}

/** Who leads on each stretch: `Apartment A ahead from 0.00% to 6.86%; market B ahead from …`. */
export const whoLeads = (
  ranges: Ranges,
  names: readonly [string, string],
  show: (value: number) => string,
): string =>
  ranges
    .map((r) => {
      const who = r.leader === null ? 'equal' : `${names[r.leader === 'x' ? 0 : 1]} ahead`;
      return `${who} from ${show(r.low)} to ${show(r.high)}`;
    })
    .join('; ');

/** Where a plan reaches what is asked of it (CR3): the value at which it starts to, or `always`,
 *  or nowhere; and the caption, `under` with every stretch before it when there are several. */
export function whereReached(
  { solutions, ranges }: Pick<GoalResult['one_off'], 'solutions' | 'ranges'>,
  show: (value: number) => string,
  always: string,
  under: string,
): [value: string, caption: string] {
  const top = ranges.at(-1)?.high ?? 0;
  if (solutions.length === 0) {
    return ranges.every((r) => r.reached)
      ? [always, under]
      : ['Not reached', `Not at any value up to ${show(top)}`];
  }
  const stretches = ranges
    .filter((r) => r.reached)
    .map((r) => `from ${show(r.low)}${r.high === top ? ' up' : ` to ${show(r.high)}`}`);
  const once = solutions.length === 1 && ranges.at(-1)?.reached;
  return [
    solutions.map(show).join(' or '),
    once ? under : `Reached ${stretches.join(' and ')}. ${under}`,
  ];
}
