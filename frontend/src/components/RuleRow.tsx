import { X } from 'lucide-react';

import type { IndicatorInfo } from '../api/indicators.ts';
import { CalendarValues } from './CalendarValues.tsx';
import { IconButton } from './IconButton.tsx';
import { OperandPicker } from './OperandPicker.tsx';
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

const valuesOf = (ref: Ref): number[] =>
  ref.kind === 'values' ? ref.values : ref.kind === 'value' ? [ref.value] : [1];

/** One condition: an operand, an operator and the other operand (a set of values for `in`). */
export function RuleRow({
  row,
  label,
  indicators,
  intervals,
  onChange,
  onRemove,
}: {
  row: Row;
  label: string;
  indicators: IndicatorInfo[];
  intervals: string[];
  onChange: (row: Row) => void;
  onRemove: () => void;
}) {
  const names = namesOf(row.left);
  const setLeft = (left: Ref) => {
    // A weekday or a month is compared with a name: start from "= Monday" / "= January".
    onChange(
      namesOf(left) ? { left, op: 'eq', right: { kind: 'value', value: 1 } } : { ...row, left },
    );
  };
  const setOp = (op: Op) => {
    if (op === 'in')
      onChange({ ...row, op, right: { kind: 'values', values: valuesOf(row.right) } });
    else if (row.op === 'in')
      onChange({ ...row, op, right: { kind: 'value', value: valuesOf(row.right)[0] ?? 1 } });
    else if (op === 'eq' && names !== null && row.right.kind !== 'value')
      onChange({ ...row, op, right: { kind: 'value', value: 1 } }); // "= Mon", not "= an indicator"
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
          values={valuesOf(row.right)}
          multi={row.op === 'in'}
          label={`${label}: value`}
          onChange={(values) => {
            onChange({
              ...row,
              right:
                row.op === 'in'
                  ? { kind: 'values', values }
                  : { kind: 'value', value: values[0] ?? 1 },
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
        />
      )}
      <IconButton label={`Remove ${label}`} icon={<X size={14} />} onClick={onRemove} />
    </div>
  );
}
