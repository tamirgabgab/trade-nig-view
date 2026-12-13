import { X } from 'lucide-react';

import type { IndicatorInfo } from '../api/indicators.ts';
import { CalendarValues } from './CalendarValues.tsx';
import { IconButton } from './IconButton.tsx';
import { OperandPicker, type FieldOption } from './OperandPicker.tsx';
import { namesOf, type Op, type Ref, type Row } from './ruleDraft.ts';
import styles from './StrategyPanel.module.css';

const OPS: { op: Op; label: string }[] = [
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

/** One condition: an operand, an operator and the other operand (a set of values for `in`). */
export function RuleRow({
  row,
  label,
  indicators,
  intervals,
  onChange,
  onRemove,
  fields,
  own,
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
  own?: string;
}) {
  const named = choices(row.left, fields);
  const names = named?.names ?? null;
  const first = named?.first ?? 1;
  const setLeft = (left: Ref) => {
    // A weekday or a month is compared with a name: start from "= Monday" / "= January".
    const next = choices(left, fields);
    onChange(
      next ? { left, op: 'eq', right: { kind: 'value', value: next.first } } : { ...row, left },
    );
  };
  const setOp = (op: Op) => {
    if (op === 'in')
      onChange({ ...row, op, right: { kind: 'values', values: valuesOf(row.right, first) } });
    else if (row.op === 'in')
      onChange({
        ...row,
        op,
        right: { kind: 'value', value: valuesOf(row.right, first)[0] ?? first },
      });
    else if (op === 'eq' && names !== null && row.right.kind !== 'value')
      onChange({ ...row, op, right: { kind: 'value', value: first } }); // "= Mon", not "= an indicator"
    else onChange({ ...row, op });
  };
  return (
    <div className={styles.row} role="group" aria-label={label}>
      <OperandPicker
        value={row.left}
        onChange={setLeft}
        indicators={indicators}
        intervals={intervals}
        allowNumber={false}
        label={`${label}: left`}
        fields={fields}
        {...(own === undefined ? {} : { own })}
      />
      <select
        className={styles.cell}
        aria-label={`${label}: operator`}
        value={row.op}
        onChange={(event) => {
          setOp(event.target.value as Op);
        }}
      >
        {OPS.map((o) => (
          <option key={o.op} value={o.op}>
            {o.label}
          </option>
        ))}
      </select>
      {names !== null && (row.op === 'eq' || row.op === 'in') ? (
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
            onChange({ ...row, right });
          }}
          indicators={indicators}
          intervals={intervals}
          allowNumber
          label={`${label}: right`}
          fields={fields}
          {...(own === undefined ? {} : { own })}
        />
      )}
      <IconButton label={`Remove ${label}`} icon={<X size={14} />} onClick={onRemove} />
    </div>
  );
}
