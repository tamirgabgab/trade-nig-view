import { Plus, X } from 'lucide-react';

import type { Interval } from '../api/bars.ts';
import type { IndicatorInfo } from '../api/indicators.ts';
import { Button } from '../components/Button.tsx';
import { IconButton } from '../components/IconButton.tsx';
import { format } from '../components/formatNumber.ts';
import { NumberField } from '../components/NumberField.tsx';
import type { FieldOption } from '../components/OperandPicker.tsx';
import { RuleRow } from '../components/RuleRow.tsx';
import {
  joinedBy,
  mostScore,
  newGroup,
  newRow,
  withoutRow,
  type Group,
  type GroupOp,
} from './screenDraft.ts';
import styles from './Screener.module.css';

const OPS: { op: GroupOp; label: string }[] = [
  { op: 'and', label: 'all of these (AND)' },
  { op: 'or', label: 'any of these (OR)' },
  { op: 'xor', label: 'an odd number of these (XOR)' },
  { op: 'at_least', label: 'at least so many of these' },
  { op: 'score', label: 'a score of these reaches' },
];

/**
 * LP9's group editor (ADR 0161), shared by the screener and the watchers (NT2): groups of rows,
 * each group's rows joined by AND, OR, XOR, "at least k" or a weighted score (LK7), every group
 * needed.
 */
export function RuleGroups({
  groups,
  onChange,
  indicators,
  intervals,
  fields,
  own,
  interval,
  extended = false,
}: {
  groups: readonly Group[];
  onChange: (groups: Group[]) => void;
  indicators: IndicatorInfo[];
  /** The longer intervals an indicator may read. */
  intervals: string[];
  fields: readonly FieldOption[];
  /** The indicator's own bars, as its interval menu names them. */
  own: string;
  /** The bars the rows are read on: an expression is checked on them (NT3). */
  interval: Interval;
  /** The rows are read on the extended hours' bars too. */
  extended?: boolean;
}) {
  const setGroup = (g: number, next: Group | null) => {
    onChange(groups.flatMap((x, i) => (i !== g ? [x] : next === null ? [] : [next])));
  };
  return (
    <>
      {groups.map((group, g) => (
        <div key={g}>
          {g > 0 && <p className={styles.and}>and</p>}
          <fieldset className={styles.group} aria-label={`Group ${String(g + 1)}`}>
            <div className={styles.groupHead}>
              <label className={styles.field}>
                Group {g + 1}: pass when
                <select
                  aria-label={`Group ${String(g + 1)} operator`}
                  value={group.op}
                  onChange={(e) => {
                    setGroup(g, joinedBy(group, e.target.value as GroupOp));
                  }}
                >
                  {OPS.map((o) => (
                    <option key={o.op} value={o.op}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </label>
              {group.op === 'at_least' && (
                <>
                  <NumberField
                    inline
                    label={`Group ${String(g + 1)} at least`}
                    text=""
                    kind="count"
                    value={group.k ?? 1}
                    min={1}
                    max={group.rows.length}
                    step={1}
                    onCommit={(v) => {
                      setGroup(g, { ...group, k: Math.round(v) });
                    }}
                  />
                  <span>of {format(group.rows.length, 'count')}</span>
                </>
              )}
              {group.op === 'score' && (
                <>
                  <NumberField
                    inline
                    label={`Group ${String(g + 1)} score`}
                    text=""
                    value={group.threshold ?? 1}
                    min={-20_000}
                    max={20_000}
                    step={0.5}
                    onCommit={(v) => {
                      setGroup(g, { ...group, threshold: v });
                    }}
                  />
                  <span>of {format(mostScore(group), 'number')}</span>
                </>
              )}
              <IconButton
                label={`Remove group ${String(g + 1)}`}
                icon={<X size={14} />}
                onClick={() => {
                  setGroup(g, null);
                }}
              />
            </div>
            {group.rows.map((row, r) => (
              <RuleRow
                key={r}
                row={row}
                label={`Row ${String(g + 1)}.${String(r + 1)}`}
                indicators={indicators}
                intervals={intervals}
                fields={fields}
                own={own}
                expressions={interval}
                extended={extended}
                weighted={group.op === 'score'}
                onChange={(next) => {
                  setGroup(g, { ...group, rows: group.rows.map((x, i) => (i === r ? next : x)) });
                }}
                onRemove={() => {
                  setGroup(g, withoutRow(group, r));
                }}
              />
            ))}
            <Button
              size="sm"
              onClick={() => {
                setGroup(g, { ...group, rows: [...group.rows, newRow()] });
              }}
            >
              <Plus size={14} /> Add row
            </Button>
          </fieldset>
        </div>
      ))}
      <Button
        onClick={() => {
          onChange([...groups, newGroup()]);
        }}
      >
        <Plus size={14} /> Add group
      </Button>
    </>
  );
}
