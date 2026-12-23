import { Plus } from 'lucide-react';
import { useMemo } from 'react';

import type { Interval } from '../api/bars.ts';
import { Button } from './Button.tsx';
import { ExpressionField } from './ExpressionField.tsx';
import {
  IDLE,
  type MachineDraft,
  MOST,
  namesOf,
  type StateDraft,
  withoutState,
  withState,
} from './machineDraft.ts';
import styles from './MachineFields.module.css';
import { MachineStateFields } from './MachineStateFields.tsx';
import { MoveRows } from './MoveRows.tsx';
import { RememberedNames } from './rememberedNames.ts';

/**
 * A watcher's state machine (LK14, ADR 0239) as a form: what starts it from Idle, its states, and
 * the one condition that cancels it. Every condition is an expression, and those after the start
 * may read what the states remember (`@level`).
 */
export function MachineFields({
  value,
  onChange,
  interval,
  extended,
}: {
  value: MachineDraft;
  onChange: (next: MachineDraft) => void;
  interval: Interval;
  extended: boolean;
}) {
  const named = namesOf(value).join(' ');
  const remembered = useMemo(() => named.split(' '), [named]);
  // A rule reads real, adjusted bars, whatever the chart shows.
  const reads = { adjusted: true, extended, transform: 'none' as const };
  const states = value.states.map((s) => ({ id: s.id, name: s.name }));
  const all = [{ id: IDLE, name: 'Idle' }, ...states];
  const setState = (next: StateDraft) => {
    onChange({ ...value, states: value.states.map((s) => (s.id === next.id ? next : s)) });
  };
  return (
    <>
      <p className={styles.note}>
        On each closed bar the machine takes one step at the most: Cancel is read first, then the
        rows of its state in their order, then the state’s time limit. While it is on its way, the
        start is not read again.
      </p>
      <fieldset className={styles.state} aria-label="Idle">
        <p className={styles.title}>Idle: where it waits for its start</p>
        <MoveRows
          moves={value.start}
          label="Idle"
          states={states}
          interval={interval}
          reads={reads}
          onChange={(start) => {
            onChange({ ...value, start });
          }}
        />
      </fieldset>
      <RememberedNames value={remembered}>
        {value.states.map((state, i) => (
          <MachineStateFields
            key={state.id}
            state={state}
            label={`State ${String(i + 1)}`}
            states={all}
            interval={interval}
            reads={reads}
            onChange={setState}
            onRemove={() => {
              onChange(withoutState(value, state.id));
            }}
          />
        ))}
        {value.states.length < MOST.states && (
          <Button
            onClick={() => {
              onChange(withState(value));
            }}
          >
            <Plus size={14} /> Add a state
          </Button>
        )}
        <div className={`${styles.line} ${styles.move}`}>
          <span className={styles.word}>Cancel, from any state back to Idle, when</span>
          <ExpressionField
            value={value.cancel}
            interval={interval}
            reads={reads}
            label="Cancel condition"
            want="bool"
            onChange={(cancel) => {
              onChange({ ...value, cancel });
            }}
          />
        </div>
      </RememberedNames>
      <p className={styles.note}>
        A state’s conditions may read @entry_close, @entry_high and @entry_low (the bar it was
        entered on), @high_since and @low_since (since that bar), and the values remembered on the
        way. A value is taken on the bar the state is entered, from what was remembered before it:
        there @high_since is the high of the state that is left.
      </p>
    </>
  );
}
