import styles from './Planner.module.css';
import { PROBLEM_FIELDS, type PlannerProblem } from './plannerProblem.tsx';

/**
 * The run's error on the result side: in full when no input on screen shows it, else a line that
 * leads to the input it is shown under.
 */
export function PlannerError({ problem, shown }: { problem: PlannerProblem; shown: string[] }) {
  const at = problem.field !== undefined && shown.includes(problem.field);
  const target = at ? PROBLEM_FIELDS[problem.field ?? ''] : undefined;
  if (target === undefined) {
    return (
      <p className={styles.error} role="alert">
        {problem.message}
      </p>
    );
  }
  const [id, name] = target;
  return (
    <p className={styles.error}>
      One input stops the run: {name}.{' '}
      <button
        type="button"
        className={styles.link}
        onClick={() => {
          const input = document.getElementById(id);
          input?.scrollIntoView({ block: 'center' });
          input?.focus();
        }}
      >
        Go to the field
      </button>
    </p>
  );
}
