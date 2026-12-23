import { Plus } from 'lucide-react';
import { useMemo, useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import type { Interval } from '../api/bars.ts';
import type { FollowedBody } from '../api/machine.ts';
import { Button } from './Button.tsx';
import { ExpressionField } from './ExpressionField.tsx';
import { MachineCoverage } from './MachineCoverage.tsx';
import { MachineDiagram } from './MachineDiagram.tsx';
import {
  IDLE,
  type MachineDraft,
  MOST,
  namesOf,
  type StateDraft,
  type StateMachine,
  type Target,
  withoutState,
  withState,
  withTarget,
} from './machineDraft.ts';
import styles from './MachineFields.module.css';
import { CANCEL, ownerOf, type Part, partOf } from './machineLayout.ts';
import { MachineStateFields } from './MachineStateFields.tsx';
import { aboutPart, partSaid } from './machineText.ts';
import { MoveRows } from './MoveRows.tsx';
import { RememberedNames } from './rememberedNames.ts';
import { useDraftMachine, type WatcherRule } from './useDraftMachine.ts';

/**
 * A watcher's state machine (LK14, ADR 0240) as it is written: its drawing (LK15, ADR 0243), where a
 * row's arrow is dragged to the state it leads to, and under it the fields of the state picked
 * there. Every condition is an expression, and those after the start may read what the states
 * remember (`@level`). The drawing's numbers are the history's on `symbol`, a moment after a change.
 */
export function MachineFields({
  value,
  onChange,
  interval,
  extended,
  symbol,
  ruleOf,
  side,
  error,
}: {
  value: MachineDraft;
  onChange: (next: MachineDraft) => void;
  interval: Interval;
  extended: boolean;
  symbol: string;
  /** The watcher's whole rule with this machine. */
  ruleOf: (machine: StateMachine) => WatcherRule;
  /** The side its follow-ups take. */
  side: FollowedBody['side'];
  /** What was wrong with it when it was sent: the state it names is picked. */
  error: string | null;
}) {
  const [picked, setPicked] = useState<Part>(String(IDLE));
  const [told, setTold] = useState(error);
  if (error !== told) {
    setTold(error);
    setPicked((error === null ? null : partSaid(value, error)) ?? picked);
  }
  const fields = useRef<HTMLDivElement>(null);
  const counted = useDraftMachine(value, interval, symbol, ruleOf);
  const named = namesOf(value).join(' ');
  const remembered = useMemo(() => named.split(' '), [named]);

  // A rule reads real, adjusted bars, whatever the chart shows.
  const reads = { adjusted: true, extended, transform: 'none' as const };
  const states = value.states.map((s) => ({ id: s.id, name: s.name }));
  const all = [{ id: IDLE, name: 'Idle' }, ...states];
  const owner = ownerOf(picked);
  const state = value.states.find((s) => String(s.id) === owner);
  const shown = owner === CANCEL || state !== undefined ? picked : String(IDLE);

  /** Show a part's fields, the cursor in its own. */
  const open = (part: Part) => {
    flushSync(() => {
      setPicked(part);
    });
    const line = part.split(' ')[1] ?? 'name';
    (
      fields.current?.querySelector<HTMLElement>(`[data-line="${line}"] input`) ??
      fields.current?.querySelector<HTMLElement>('input')
    )?.focus();
  };
  const lead = (part: Part, to: Target) => {
    const [id, line] = [Number(ownerOf(part)), part.split(' ')[1]];
    const kind = line === 'add' || line === 'limit' ? line : Number(line);
    onChange(withTarget(value, id, kind, to));
    if (line !== 'add')
      setPicked(part); // it has its condition: the drawing stays in view
    else open(partOf(id, (value.states.find((s) => s.id === id)?.moves ?? value.start).length));
  };

  return (
    <>
      <p className={styles.note}>
        On each closed bar the machine takes one step at the most: Cancel is read first, then the
        rows of its state in their order, then the state’s time limit. While it is on its way, the
        start is not read again.
      </p>
      <MachineDiagram
        draft={value}
        label="State machine"
        cover={counted.coverage?.states ?? null}
        waits={counted.waits}
        stands={null}
        picked={shown}
        onPick={(part) => {
          if (part.endsWith('add'))
            lead(part, ownerOf(part) === String(IDLE) ? (states[0]?.id ?? null) : IDLE);
          else open(part);
        }}
        onWire={lead}
      />
      <p className={`${styles.note} ${styles.said}`} aria-live="polite">
        {counted.error !== null
          ? `No counts yet. ${counted.error}`
          : aboutPart(value, shown, counted.waits ? null : (counted.coverage?.states ?? null))}
      </p>
      {value.states.length < MOST.states && (
        <Button
          className={styles.add}
          onClick={() => {
            const next = withState(value);
            onChange(next);
            open(String(next.states.at(-1)?.id));
          }}
        >
          <Plus size={14} /> Add a state
        </Button>
      )}
      <div ref={fields} className={styles.fields}>
        {ownerOf(shown) === String(IDLE) ? (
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
        ) : (
          <RememberedNames value={remembered}>
            {state === undefined ? (
              <fieldset className={styles.state} aria-label="Cancel">
                <p className={styles.title}>Cancel: from any state back to Idle</p>
                <div className={`${styles.line} ${styles.move}`} data-line="when">
                  <span className={styles.word}>When</span>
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
              </fieldset>
            ) : (
              <MachineStateFields
                key={state.id}
                state={state}
                label={`State ${String(state.id)}`}
                states={all}
                interval={interval}
                reads={reads}
                onChange={(next: StateDraft) => {
                  onChange({
                    ...value,
                    states: value.states.map((s) => (s.id === next.id ? next : s)),
                  });
                }}
                onRemove={() => {
                  onChange(withoutState(value, state.id));
                }}
              />
            )}
            <p className={styles.note}>
              A condition may read @entry_close, @entry_high and @entry_low (the bar its state was
              entered on), @high_since and @low_since (since that bar), and the values remembered on
              the way. A value is taken on the bar the state is entered, from what was remembered
              before it: there @high_since is the high of the state that is left.
            </p>
          </RememberedNames>
        )}
      </div>
      <details className={styles.counts} aria-busy={counted.waits}>
        <summary>How often each state was reached, and what followed</summary>
        {counted.body !== null && counted.coverage !== null ? (
          <MachineCoverage
            symbol={symbol}
            of={counted.body.of}
            replay={counted.body.replay}
            coverage={counted.coverage}
            scope={counted.body.of.rule.scope ?? {}}
            side={side}
          />
        ) : (
          <p className={styles.note}>No counts yet.</p>
        )}
      </details>
    </>
  );
}
