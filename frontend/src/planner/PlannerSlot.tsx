import { useEffect, useId, useRef } from 'react';

import { homesOf, usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import {
  formsOf,
  slotsOf,
  SLOTS,
  usePlannerStore,
  withdrawsOf,
  type Slot,
} from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { Button } from '../components/Button.tsx';

/** Whether an option's forms differ from option A's: making it the same would lose them. */
function differ(slot: Slot): boolean {
  const forms = formsOf(usePlannerStore.getState());
  const plans = withdrawsOf(usePlannerStore.getState());
  const homes = homesOf(usePlannerHomeStore.getState());
  return (
    JSON.stringify([forms.a, homes.a, plans.a]) !==
    JSON.stringify([forms[slot], homes[slot], plans[slot]])
  );
}

/**
 * How many options the planner compares (two to four, TY7), which of them share option A's forms,
 * and which one the Market, Apartment and Withdraw tabs show (one switch for every tab).
 */
export function PlannerSlot() {
  const count = usePlannerStore((s) => s.count);
  const same = usePlannerStore((s) => s.same);
  const slot = usePlannerStore((s) => s.slot);
  const confirming = usePlannerStore((s) => s.joining);
  const boxes = useRef<Partial<Record<Slot, HTMLInputElement | null>>>({});
  const keep = useRef<HTMLButtonElement>(null);
  // The safe answer takes the focus, so the question is heard and Enter keeps both options.
  useEffect(() => {
    if (confirming !== null) keep.current?.focus();
  }, [confirming]);
  const setConfirming = (joining: Slot | null) => {
    const asked = usePlannerStore.getState().joining;
    usePlannerStore.setState({ joining });
    // Answered: the keyboard goes back to the box the question came from.
    if (joining === null && asked !== null) boxes.current[asked]?.focus();
  };
  const group = useId();
  const market = usePlannerStore.getState();
  const home = usePlannerHomeStore.getState();
  const choose = (next: Slot) => {
    market.swap(next);
    home.swap(next);
  };
  const others = slotsOf(count).slice(1);
  const allSame = others.every((each) => same[each]);
  // The same: option A on screen if it was this one, read from A's forms from here on.
  const join = (target: Slot) => {
    if (slot === target) choose('a');
    market.setSame(target, true);
    setConfirming(null);
  };
  // Apart: the option starts as a copy of option A as it is now.
  const part = (target: Slot) => {
    market.copyFromA(target);
    home.copyFromA(target);
    market.setSame(target, false);
  };
  const last = SLOTS[count - 1] ?? 'b';
  const remove = () => {
    if (slot === last) choose('a');
    if (confirming === last) setConfirming(null);
    market.setCount(count - 1);
  };
  const box = count === 2 ? 'the box' : 'a box';
  return (
    <div className={styles.slot}>
      {others.map((each) => {
        const name = each.toUpperCase();
        return (
          <label key={each}>
            <input
              ref={(input) => {
                boxes.current[each] = input;
              }}
              type="checkbox"
              checked={same[each]}
              onChange={(event) => {
                // Forms of the option that differ from A's would be lost: that is asked first.
                if (!event.target.checked) part(each);
                else if (differ(each)) setConfirming(each);
                else join(each);
              }}
            />
            Option {name} is the same as option A
          </label>
        );
      })}
      <div className={styles.segments} role="radiogroup" aria-label="Option being edited">
        {slotsOf(count).map((each) => (
          <label key={each}>
            <input
              type="radio"
              name={group}
              checked={slot === each}
              disabled={allSame || same[each]}
              onChange={() => {
                choose(each);
              }}
            />
            Option {each.toUpperCase()}
          </label>
        ))}
      </div>
      <Button
        disabled={count === SLOTS.length}
        onClick={() => {
          market.setCount(count + 1);
        }}
      >
        Add an option
      </Button>
      {count > 2 && <Button onClick={remove}>Remove option {last.toUpperCase()}</Button>}
      {confirming !== null && (
        <div
          className={styles.buttons}
          role="alertdialog"
          aria-label={`Option ${confirming.toUpperCase()}’s forms differ from option A’s. Replace option ${confirming.toUpperCase()} with option A?`}
        >
          <Button
            onClick={() => {
              join(confirming);
            }}
          >
            Replace option {confirming.toUpperCase()} with option A
          </Button>
          <Button
            ref={keep}
            onClick={() => {
              setConfirming(null);
            }}
          >
            Keep both options
          </Button>
        </div>
      )}
      <p className={styles.note}>
        {allSame
          ? count === 2
            ? 'Compare builds both options from these forms; untick the box to give option B its own.'
            : 'Compare builds every option from these forms; untick a box to give an option its own.'
          : `The Market, Apartment and Withdraw tabs show this option; ticking ${box} copies option A again.`}
      </p>
    </div>
  );
}
