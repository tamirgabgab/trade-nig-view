import { Plus, X } from 'lucide-react';

import type { Interval } from '../api/bars.ts';
import { Button } from './Button.tsx';
import { ExpressionField } from './ExpressionField.tsx';
import { IconButton } from './IconButton.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { MOST, type MoveDraft } from './machineDraft.ts';
import styles from './MachineFields.module.css';
import type { ExpressionReads } from './ruleTarget.ts';
import { StateSelect, type StateOption } from './StateSelect.tsx';

/** What leaves a state of a machine (LK14): "when an expression is true, go to a state", in order. */
export function MoveRows({
  moves,
  onChange,
  label,
  states,
  interval,
  reads,
}: {
  moves: readonly MoveDraft[];
  onChange: (moves: MoveDraft[]) => void;
  /** The state they leave, as their fields' names begin. */
  label: string;
  /** Where they can go. */
  states: readonly StateOption[];
  interval: Interval;
  reads: ExpressionReads;
}) {
  const set = (at: number, patch: Partial<MoveDraft>) => {
    onChange(moves.map((m, i) => (i === at ? { ...m, ...patch } : m)));
  };
  return (
    <>
      {moves.map((move, i) => {
        const name = `${label} row ${String(i + 1)}`;
        return (
          <div
            key={i}
            className={`${styles.line} ${styles.move}`}
            role="group"
            aria-label={name}
            data-line={i}
          >
            <span className={styles.word}>When</span>
            <ExpressionField
              value={move.when}
              interval={interval}
              reads={reads}
              label={`${name} condition`}
              want="bool"
              onChange={(when) => {
                set(i, { when });
              }}
            />
            <label className={styles.inline}>
              go to
              <StateSelect
                label={`${name} goes to`}
                value={move.to}
                states={states}
                className={panel.control}
                onChange={(to) => {
                  set(i, { to });
                }}
              />
            </label>
            <IconButton
              label={`Remove ${name}`}
              icon={<X size={14} />}
              onClick={() => {
                onChange(moves.filter((_, k) => k !== i));
              }}
            />
          </div>
        );
      })}
      {moves.length < MOST.moves && (
        <Button
          size="sm"
          aria-label={`Add row to ${label}`}
          onClick={() => {
            onChange([...moves, { when: '', to: states[0]?.id ?? null }]);
          }}
        >
          <Plus size={14} /> Add row
        </Button>
      )}
    </>
  );
}
