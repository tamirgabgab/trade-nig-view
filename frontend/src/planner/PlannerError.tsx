import styles from './Planner.module.css';
import { fieldTarget, goToField, type PlannerProblem } from './plannerProblem.tsx';

/**
 * The run's error on the result side. When it is about an input, a button leads to it, on its
 * tab and option (UX7); when that input is on screen with the error under it (`shown`), a line
 * stands in for the message.
 */
export function PlannerError({
  problem,
  shown = [],
}: {
  problem: PlannerProblem;
  shown?: string[];
}) {
  const { field } = problem;
  const target = field === undefined ? null : fieldTarget(field);
  if (target === null) {
    return (
      <p className={styles.error} role="alert">
        {problem.message}
      </p>
    );
  }
  const here = shown.includes(field ?? '');
  const option = target.slot === null ? '' : ` (option ${target.slot.toUpperCase()})`;
  return (
    <p className={styles.error} role={here ? undefined : 'alert'}>
      {here ? `One input stops the run: ${target.name}.` : problem.message}{' '}
      <button
        type="button"
        className={styles.link}
        onClick={() => {
          goToField(target);
        }}
      >
        Go to the field{option}
      </button>
    </p>
  );
}
