import type { Condition, Operand, RulesStrategy } from '../api/strategies.ts';
import { MONTHS, WEEKDAYS } from './ruleDraft.ts';

/** Readable rules for the Strategy tab (P4 B0); the rule builder arrives in B2. */

const OPS: Record<Condition['op'], string> = {
  lt: '<',
  gt: '>',
  crosses_above: 'crosses above',
  crosses_below: 'crosses below',
  eq: '=',
  in: 'is one of',
};

type Indicators = NonNullable<RulesStrategy['indicators']>;

export function operandText(op: Operand, indicators: Indicators): string {
  const ago = op.ago > 0 ? ` ${String(op.ago)} bars ago` : '';
  if (op.value !== null && op.value !== undefined) return String(op.value);
  if (op.price !== null && op.price !== undefined) return `${op.price}${ago}`;
  const ind = indicators[op.indicator ?? -1];
  if (ind === undefined) return '?';
  const params = Object.values(ind.params ?? {}).join(', ');
  const name = `${ind.id.toUpperCase()}${params === '' ? '' : `(${params})`}`;
  const output = op.output === ind.id || op.output === 'ma' ? '' : ` ${op.output ?? ''}`;
  const interval = ind.interval === null || ind.interval === undefined ? '' : ` ${ind.interval}`;
  return `${name}${output}${interval}${ago}`;
}

export function conditionText(c: Condition, indicators: Indicators): string {
  const left = operandText(c.left, indicators);
  const ind = indicators[c.left.indicator ?? -1];
  const names =
    ind?.id === 'calendar' && c.left.output === 'weekday'
      ? WEEKDAYS
      : ind?.id === 'calendar' && c.left.output === 'month'
        ? MONTHS
        : null;
  const word = (v: number) => names?.[v - 1] ?? String(v);
  if (c.right.values !== null && c.right.values !== undefined) {
    return `${left} ${OPS[c.op]} {${c.right.values.map(word).join(', ')}}`;
  }
  const right =
    c.right.value !== null && c.right.value !== undefined
      ? word(c.right.value)
      : operandText(c.right, indicators);
  return `${left} ${OPS[c.op]} ${right}`;
}

/** One line per group (its conditions ANDed); the groups are ORed. */
export function groupsText(groups: readonly Condition[][], indicators: Indicators): string[] {
  return groups.map((g) => g.map((c) => conditionText(c, indicators)).join(' and '));
}

type Exits = NonNullable<RulesStrategy['exits']>;

function levelText(level: NonNullable<Exits['stop']>, atrLength: number): string {
  return level.kind === 'percent'
    ? `${String(level.value)} %`
    : `${String(level.value)} × ATR(${String(atrLength)})`;
}

/** The exits as the engine (B1) will run them. */
export function exitsText(exits: Exits | undefined): string[] {
  const e: Partial<Exits> = exits ?? {};
  const atr = e.atr_length ?? 14;
  return [
    ...((e.on_opposite ?? true) ? ['on the other side’s entry'] : []),
    ...(e.stop ? [`stop ${levelText(e.stop, atr)}`] : []),
    ...(e.target ? [`target ${levelText(e.target, atr)}`] : []),
    ...(e.trailing ? [`trailing stop ${levelText(e.trailing, atr)}`] : []),
    ...(e.time_stop_bars ? [`after ${String(e.time_stop_bars)} bars`] : []),
  ];
}
