import { X } from 'lucide-react';

import type { IndicatorInfo } from '../api/indicators.ts';
import { CalendarValues } from './CalendarValues.tsx';
import { IconButton } from './IconButton.tsx';
import { NumberField } from './NumberField.tsx';
import { OperandPicker, type FieldOption } from './OperandPicker.tsx';
import type { Interval } from '../api/bars.ts';
import { canHold, IS_TRUE, namesOf, type Ref, type Row, type RowOp } from './ruleDraft.ts';
import styles from './StrategyPanel.module.css';

const OPS: { op: RowOp; label: string }[] = [
  { op: 'gt', label: '>' },
  { op: 'lt', label: '<' },
  { op: 'crosses_above', label: 'crosses above' },
  { op: 'crosses_below', label: 'crosses below' },
  { op: 'eq', label: '=' },
  { op: 'in', label: 'is one of' },
];

const valuesOf = (ref: Ref, first = 1): number[] =>
  ref.kind === 'values' ? ref.values : ref.kind === 'value' ? [ref.value] : [first];

/** The names of what `ref` reads, and the first one's value (a weekday, a regime), or null. */
function choices(ref: Ref, fields: readonly FieldOption[] | undefined) {
  const field = ref.kind === 'field' ? fields?.find((f) => f.id === ref.field) : undefined;
  if (field?.names !== undefined) return { names: field.names, first: field.first ?? 0 };
  const names = namesOf(ref);
  return names === null ? null : { names, first: 1 };
}

/** Where `until` starts: a tenth of the row's number past it (1 from zero). */
const beyond = (row: Row): number => {
  const on = row.right.kind === 'value' ? row.right.value : 0;
  const band = Math.abs(on) / 10 || 1;
  // eslint-disable-next-line no-restricted-syntax -- an input's value, not a displayed number
  return Number((row.op === 'lt' ? on + band : on - band).toPrecision(6));
};

/** The row after an edit: a band stays only while it fits. Another operator or a right side that is
 *  no number drops it; a number at or past it moves it. */
const fitted = (was: Row, next: Row): Row => {
  if (next.until === undefined) return next;
  if (next.op !== was.op || next.right.kind !== 'value' || !canHold(next))
    return { ...next, until: undefined };
  const on = next.right.value;
  const past = next.op === 'lt' ? next.until <= on : next.until >= on;
  return past ? { ...next, until: beyond(next) } : next;
};

/** One condition: an operand, an operator and the other operand (a set of values for `in`). Its
 *  fields wrap in a block of their own, so its remove button stays at the end of the first line. */
export function RuleRow({
  row,
  label,
  indicators,
  intervals,
  onChange,
  onRemove,
  fields,
  own,
  expressions,
  extended = false,
  weighted = false,
}: {
  row: Row;
  label: string;
  indicators: IndicatorInfo[];
  intervals: string[];
  onChange: (row: Row) => void;
  onRemove: () => void;
  /** The screener's fields, in place of the prices (LP9). */
  fields?: readonly FieldOption[];
  /** The indicator's own bars, as its interval menu names them. */
  own?: string | undefined;
  /** The bars an expression is read on (NT3): the screener's and the watchers' rows only. */
  expressions?: Interval | undefined;
  /** Their bars have the extended hours too. */
  extended?: boolean;
  /** The row has a weight: its group is a score (LK7). */
  weighted?: boolean;
}) {
  const alone = row.op === IS_TRUE;
  const named = choices(row.left, fields);
  const names = named?.names ?? null;
  const first = named?.first ?? 1;
  const edit = (next: Row) => {
    onChange(fitted(row, next));
  };
  const setLeft = (left: Ref) => {
    // A weekday or a month is compared with a name: start from "= Monday" / "= January".
    const next = choices(left, fields);
    if (next) edit({ ...row, left, op: 'eq', right: { kind: 'value', value: next.first } });
    // A new expression starts as a true/false row; anything else is compared again.
    else if (left.kind === 'expr' && row.left.kind !== 'expr') edit({ ...row, left, op: IS_TRUE });
    else if (left.kind !== 'expr' && alone) edit({ ...row, left, op: 'gt' });
    else edit({ ...row, left });
  };
  const setOp = (op: RowOp) => {
    if (op === 'in')
      edit({ ...row, op, right: { kind: 'values', values: valuesOf(row.right, first) } });
    else if (row.op === 'in')
      edit({
        ...row,
        op,
        right: { kind: 'value', value: valuesOf(row.right, first)[0] ?? first },
      });
    else if (op === 'eq' && names !== null && row.right.kind !== 'value')
      edit({ ...row, op, right: { kind: 'value', value: first } }); // "= Mon", not "= an indicator"
    else edit({ ...row, op });
  };
  const holds = expressions !== undefined && canHold(row);
  return (
    <div className={styles.row} role="group" aria-label={label}>
      <div className={styles.parts}>
        <OperandPicker
          value={row.left}
          onChange={setLeft}
          indicators={indicators}
          intervals={intervals}
          allowNumber={false}
          label={`${label}: left`}
          fields={fields}
          own={own}
          expressions={expressions}
          extended={extended}
          want={alone ? 'bool' : 'any'}
        />
        <select
          className={styles.cell}
          aria-label={`${label}: operator`}
          value={row.op}
          onChange={(event) => {
            setOp(event.target.value as RowOp);
          }}
        >
          {row.left.kind === 'expr' && <option value={IS_TRUE}>is true</option>}
          {OPS.map((o) => (
            <option key={o.op} value={o.op}>
              {o.label}
            </option>
          ))}
        </select>
        {alone ? null : names !== null && (row.op === 'eq' || row.op === 'in') ? (
          <CalendarValues
            names={names}
            first={first}
            values={valuesOf(row.right, first)}
            multi={row.op === 'in'}
            label={`${label}: value`}
            onChange={(values) => {
              onChange({
                ...row,
                right:
                  row.op === 'in'
                    ? { kind: 'values', values }
                    : { kind: 'value', value: values[0] ?? first },
              });
            }}
          />
        ) : row.op === 'in' ? (
          <input
            key={valuesOf(row.right).join(',')} // a new set from outside (a new left) shows anew
            className={styles.cell}
            aria-label={`${label}: values`}
            defaultValue={valuesOf(row.right).join(', ')}
            onBlur={(event) => {
              const values = event.target.value
                .split(',')
                .filter((v) => v.trim() !== '')
                .map(Number)
                .filter(Number.isFinite);
              if (values.length > 0) onChange({ ...row, right: { kind: 'values', values } });
            }}
          />
        ) : (
          <OperandPicker
            value={row.right}
            onChange={(right) => {
              edit({ ...row, right });
            }}
            indicators={indicators}
            intervals={intervals}
            allowNumber
            label={`${label}: right`}
            fields={fields}
            own={own}
            expressions={expressions}
            extended={extended}
          />
        )}
        {holds && (
          <span className={styles.until}>
            <label
              className={styles.until}
              title="Keep the row true until the value is back past a second number, so it does not switch on and off around the first"
            >
              <input
                type="checkbox"
                aria-label={`${label}: stays true until`}
                checked={row.until !== undefined}
                onChange={(event) => {
                  onChange({ ...row, until: event.target.checked ? beyond(row) : undefined });
                }}
              />
              {row.until === undefined
                ? 'stays true until…'
                : `stays true until ${row.op === 'lt' ? '>' : '<'}`}
            </label>
            {row.until !== undefined && (
              <NumberField
                inline
                label={`${label}: until value`}
                text=""
                value={row.until}
                min={-1e12}
                max={1e12}
                step={1}
                onCommit={(until) => {
                  onChange({ ...row, until });
                }}
              />
            )}
          </span>
        )}
        {weighted && (
          <NumberField
            inline
            label={`${label}: weight`}
            text="weight"
            value={row.weight ?? 1}
            min={-1000}
            max={1000}
            step={0.5}
            onCommit={(weight) => {
              onChange({ ...row, weight });
            }}
          />
        )}
      </div>
      <IconButton
        label={`Remove ${label}`}
        icon={<X size={14} />}
        tooltipSide="bottom-end"
        onClick={onRemove}
      />
    </div>
  );
}
