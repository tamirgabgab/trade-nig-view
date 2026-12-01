import { useId, type ReactNode } from 'react';

import styles from './Planner.module.css';

/**
 * The result side before a tab's first run (G6): what the tab answers, three steps, and its run
 * button, so the side is never blank.
 */
export function PlannerGuide({
  answers,
  steps,
  note,
  children,
}: {
  answers: string;
  steps: string[];
  note?: string;
  /** The tab's run button(s), outside its form: `form` names it. */
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section className={styles.guide} aria-labelledby={id}>
      <h2 id={id} className={styles.guideTitle}>
        What this tab answers
      </h2>
      <p className={styles.guideLead}>{answers}</p>
      <ol className={styles.steps}>
        {steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      <div className={styles.guideActions}>{children}</div>
      {note !== undefined && <p className={styles.note}>{note}</p>}
    </section>
  );
}
