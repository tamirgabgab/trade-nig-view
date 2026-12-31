import { createContext, useContext, type ReactNode } from 'react';

import { ApiError } from '../api/client.ts';
import { formatDay } from '../components/calendar.ts';
import { usePlannerHomeStore } from '../store/plannerHomeStore.ts';
import { readSlot, usePlannerStore, type Slot } from '../store/plannerStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Planner.module.css';

/**
 * Why a run failed. `field` names the input it is about and `fix` the one date that clears it,
 * when the backend knows them (ADR 0081).
 */
export interface PlannerProblem {
  message: string;
  field?: string | undefined;
  fix?: string | undefined;
}

export const problemOf = (cause: unknown): PlannerProblem =>
  cause instanceof ApiError
    ? { message: cause.message, field: cause.field, fix: cause.fix }
    : { message: cause instanceof Error ? cause.message : 'The request failed' };

/** The inputs a run's error can be about: the input's id, its name, the fix's verb, its tab. */
export const PROBLEM_FIELDS: Record<string, [id: string, name: string, verb: string, tab: string]> =
  {
    deposits: ['planner-first-deposit', 'the first deposit’s date', 'Start on', 'market'],
    sell: ['planner-sell', 'Sell everything on', 'Sell on', 'market'],
    withdraw_start: ['planner-withdraw-start', 'Starts on', 'Start on', 'withdraw'],
    withdraw_years: ['planner-withdraw-years', 'Years', '', 'withdraw'],
    home_start: ['planner-home-start', 'Bought on', '', 'home'],
    home_end: ['planner-home-end', 'Sold on', '', 'home'],
    home_equity: ['planner-home-equity', 'Equity', '', 'home'],
    home_tracks: ['planner-home-tracks', 'the mortgage tracks', '', 'home'],
    hindsight_start: [
      'planner-hindsight-start',
      'the first deposit’s date',
      'Start on',
      'hindsight',
    ],
    hindsight_end: ['planner-hindsight-end', 'The plan ends on', 'End on', 'hindsight'],
    mortgage_start: ['planner-mortgage-start', 'Taken on', '', 'mortgage'],
    mortgage_tracks: ['planner-mortgage-tracks', 'the mortgage tracks', '', 'mortgage'],
    mortgage_track: ['planner-mortgage-track', 'Repaid from', '', 'mortgage'],
    mortgage_day: ['planner-mortgage-day', 'Repaid on', '', 'mortgage'],
    mortgage_amount: ['planner-mortgage-amount', 'Amount', '', 'mortgage'],
    mortgage_average: ['planner-mortgage-average', 'Average rate now', '', 'mortgage'],
    mortgage_new: ['planner-mortgage-new', 'the new loans', '', 'mortgage'],
    contents: ['planner-compare-contents', 'what each option holds', '', 'compare'],
  };

/** The input an error's field names, and the option it is in ("b.home_equity": option B's). */
export function fieldTarget(
  field: string,
): { id: string; name: string; tab: string; slot: Slot | null } | null {
  const slot = field[1] === '.' ? readSlot(field[0]) : null;
  const target = PROBLEM_FIELDS[slot === null ? field : field.slice(2)];
  if (target === undefined) return null;
  const [id, name, , tab] = target;
  return { id, name, tab, slot };
}

/** Shows the input on its tab and option (UX7), then scrolls to it and focuses it. */
export function goToField(target: NonNullable<ReturnType<typeof fieldTarget>>) {
  useUiStore.getState().openPage('planner', target.tab);
  const planner = usePlannerStore.getState();
  // An option that is the same as A is built from A's forms: those are the ones to show.
  const slot = target.slot !== null && planner.same[target.slot] ? 'a' : target.slot;
  if (slot !== null && planner.slot !== slot) {
    planner.swap(slot);
    usePlannerHomeStore.getState().swap(slot);
  }
  // After the tab and the option are on screen.
  window.setTimeout(() => {
    const input = document.getElementById(target.id);
    input?.scrollIntoView({ block: 'center' });
    input?.focus();
  }, 0);
}

/** A tab's run error and how its fix is applied to the tab's inputs. */
export const ProblemContext = createContext<{
  problem: PlannerProblem | null;
  apply: (field: string, day: string) => void;
} | null>(null);

/** The error a run reported about `field`, with its fix button; null when it is not about it. */
export function fieldProblem(
  problem: PlannerProblem | null,
  field: string,
  apply: (field: string, day: string) => void,
): ReactNode {
  if (problem?.field !== field) return null;
  const { fix } = problem;
  return (
    <>
      {problem.message}
      {fix !== undefined && (
        <button
          type="button"
          className={styles.fix}
          onClick={() => {
            apply(field, fix);
          }}
        >
          {PROBLEM_FIELDS[field]?.[2]} {formatDay(fix)}
        </button>
      )}
    </>
  );
}

/** A run's error under its input; `id` is what the input's `describedBy` names. */
export function fieldError(id: string | undefined, problem: ReactNode): ReactNode {
  return problem === null ? null : (
    <span id={`${id ?? ''}-error`} className={styles.fieldError} role="alert">
      {problem}
    </span>
  );
}

/** `fieldProblem` for an input inside a tab's form, from the tab's context. */
export function useFieldProblem(field: string): ReactNode {
  const context = useContext(ProblemContext);
  return context === null ? null : fieldProblem(context.problem, field, context.apply);
}
