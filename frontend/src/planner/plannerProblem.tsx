import { createContext, useContext, type ReactNode } from 'react';

import { ApiError } from '../api/client.ts';
import { formatDay } from '../components/calendar.ts';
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

/** The inputs a run's error can be shown under: the input's id, its name, the fix's verb. */
export const PROBLEM_FIELDS: Record<string, [id: string, name: string, verb: string]> = {
  deposits: ['planner-first-deposit', 'the first deposit’s date', 'Start on'],
  sell: ['planner-sell', 'Sell everything on', 'Sell on'],
  withdraw_start: ['planner-withdraw-start', 'Starts on', 'Start on'],
  withdraw_years: ['planner-withdraw-years', 'Years', ''],
};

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
