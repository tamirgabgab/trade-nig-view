import { Plus, X } from 'lucide-react';

import type { Interval } from '../api/bars.ts';
import { Button } from './Button.tsx';
import { ExpressionField } from './ExpressionField.tsx';
import { IconButton } from './IconButton.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { MOST, type RememberDraft, type StateDraft } from './machineDraft.ts';
import styles from './MachineFields.module.css';
import { MoveRows } from './MoveRows.tsx';
import { NumberField } from './NumberField.tsx';
import type { ExpressionReads } from './ruleTarget.ts';
import { StateSelect, type StateOption } from './StateSelect.tsx';

/** One state of a watcher's machine (LK14), the one picked in its drawing: its name, what leaves
 *  it, its time limit, whether entering it rings, and the values it remembers. */
export function MachineStateFields({
  state,
  onChange,
  onRemove,
  label,
  states,
  interval,
  reads,
}: {
  state: StateDraft;
  onChange: (state: StateDraft) => void;
  onRemove: () => void;
  /** Its place in the list, as its fields' names begin ("State 2"). */
  label: string;
  /** Every state, Idle first. */
  states: readonly StateOption[];
  interval: Interval;
  reads: ExpressionReads;
}) {
  const set = (patch: Partial<StateDraft>) => {
    onChange({ ...state, ...patch });
  };
  const keep = (at: number, patch: Partial<RememberDraft>) => {
    set({ remember: state.remember.map((r, i) => (i === at ? { ...r, ...patch } : r)) });
  };
  return (
    <fieldset className={styles.state} aria-label={label}>
      <div className={styles.line} data-line="name">
        <label className={styles.inline}>
          State
          <input
            aria-label={`${label} name`}
            className={panel.control}
            value={state.name}
            maxLength={24}
            onChange={(e) => {
              set({ name: e.target.value });
            }}
          />
        </label>
        <label className={panel.check}>
          <input
            type="checkbox"
            aria-label={`${label} rings on entering`}
            checked={state.ring}
            onChange={(e) => {
              set({ ring: e.target.checked });
            }}
          />
          Ring on entering
        </label>
        <IconButton
          label={`Remove ${label.toLowerCase()}`}
          icon={<X size={14} />}
          onClick={onRemove}
        />
      </div>
      <MoveRows
        moves={state.moves}
        label={label}
        states={states}
        interval={interval}
        reads={reads}
        onChange={(moves) => {
          set({ moves });
        }}
      />
      <div className={styles.line} data-line="limit">
        <NumberField
          inline
          label={`${label} time limit (bars)`}
          text="After"
          kind="count"
          value={state.limit}
          min={1}
          max={MOST.bars}
          step={1}
          onCommit={(v) => {
            set({ limit: Math.round(v) });
          }}
        />
        <label className={styles.inline}>
          bars at the most, go to
          <StateSelect
            label={`${label} time limit goes to`}
            value={state.after}
            states={states}
            className={panel.control}
            onChange={(after) => {
              set({ after });
            }}
          />
        </label>
      </div>
      {state.remember.map((r, i) => {
        const name = `${label} remembered value ${String(i + 1)}`;
        return (
          <div
            key={i}
            className={`${styles.line} ${styles.move}`}
            role="group"
            aria-label={name}
            data-line={`@${String(i)}`}
          >
            <label className={styles.inline}>
              Remember @
              <input
                aria-label={`${name} name`}
                className={`${panel.control} ${styles.name}`}
                value={r.name}
                maxLength={16}
                spellCheck={false}
                autoComplete="off"
                onChange={(e) => {
                  keep(i, { name: e.target.value });
                }}
              />
              =
            </label>
            <ExpressionField
              value={r.expr}
              interval={interval}
              reads={reads}
              label={`${name} expression`}
              onChange={(expr) => {
                keep(i, { expr });
              }}
            />
            <IconButton
              label={`Remove ${name}`}
              icon={<X size={14} />}
              onClick={() => {
                set({ remember: state.remember.filter((_, k) => k !== i) });
              }}
            />
          </div>
        );
      })}
      {state.remember.length < MOST.remembered && (
        <Button
          size="sm"
          aria-label={`Remember a value in ${label}`}
          onClick={() => {
            set({ remember: [...state.remember, { name: '', expr: '' }] });
          }}
        >
          <Plus size={14} /> Remember a value
        </Button>
      )}
    </fieldset>
  );
}
