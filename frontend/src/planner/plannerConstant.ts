import type { ConstantResult } from '../api/planner.ts';
import { plainPercent, shekels, span } from './plannerFormat.ts';

export type ConstantAxis = ConstantResult['axes'][number];
/** The inputs moved from the plan, by their id. */
export type Moved = Partial<Record<ConstantAxis['id'], number>>;

/** An input's value in its own unit: `4.60%`, `₪600,000.00`, `10 years`. */
export const axisValue = (unit: ConstantAxis['unit'], value: number) =>
  ({ rate: plainPercent, money: shekels, months: span })[unit](value);

/** The special cases: the plan with these inputs moved. One the plan does not have (no loan, a
 *  value out of its input's range) is not offered. */
const CASES: readonly (readonly [id: string, name: string, moved: (of: Plan) => Moved])[] = [
  ['plan', 'The plan', () => ({})],
  [
    'free',
    'No taxes or account fees',
    (plan) => ({
      betterment_tax: 0, // not an input when the plan has a table of its own for it
      ...Object.fromEntries(
        [...plan.values()]
          .filter((a) => (a.group === 'Taxes' && a.id !== 'income') || a.group === 'Account fees')
          .map((a) => [a.id, 0]),
      ),
    }),
  ],
  ['prices', 'No inflation', () => ({ inflation: 0 })],
  ['cash', 'No loan', (plan) => ({ equity: at(plan, plan.has('equity') ? 'price' : 'equity') })],
  // The loan's rate as the bank writes it is paid monthly: at its yearly equivalent, borrowing a
  // shekel and leaving one in the market cancel out.
  [
    'rate',
    'The market earns the loan’s rate',
    (plan) => ({ market: (1 + at(plan, 'loan_rate') / 12) ** 12 - 1 }),
  ],
  ['same', 'The apartment grows like the market', (plan) => ({ appreciation: at(plan, 'market') })],
];
type Plan = ReadonlyMap<ConstantAxis['id'], ConstantAxis>;
const at = (plan: Plan, id: ConstantAxis['id']) => plan.get(id)?.plan ?? NaN;

export interface ConstantCase {
  id: string;
  name: string;
  moved: Moved;
}

export function constantCases(axes: readonly ConstantAxis[]): ConstantCase[] {
  const plan = new Map(axes.map((a) => [a.id, a]));
  return CASES.map(([id, name, moved]) => ({ id, name, moved: moved(plan) })).filter(({ moved }) =>
    Object.entries(moved).every(([id, value]) => {
      const axis = plan.get(id as ConstantAxis['id']);
      return axis !== undefined && value >= axis.low && value <= axis.high;
    }),
  );
}

/** The case whose inputs are exactly those moved; null: moved by hand. */
export const caseOf = (cases: readonly ConstantCase[], moved: Moved): ConstantCase | null => {
  const key = (of: Moved) => JSON.stringify(Object.entries(of).sort());
  return cases.find((c) => key(c.moved) === key(moved)) ?? null;
};
