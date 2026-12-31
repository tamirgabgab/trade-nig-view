import type { ReactNode } from 'react';

import type { HindsightRequest } from '../../api/hindsight.ts';
import type { JobWatch } from '../../api/jobs.ts';
import { Button } from '../../components/Button.tsx';
import styles from '../Planner.module.css';
import { PlannerError } from '../PlannerError.tsx';
import { PlannerProgress } from '../PlannerProgress.tsx';
import own from './Hindsight.module.css';
import { useAnswer } from '../useAnswer.ts';
import { untilItsEnd, type HindsightRun } from './hindsightRun.ts';

/** Something more of a run, computed in the background on a click of its own (MX5, MX6). A new run
 *  drops the answer, and stops one still on its way. */
export function HindsightComparison<T>({
  run,
  id,
  title,
  about,
  button,
  fields,
  ask,
  heading,
  children,
}: {
  /** Null: no run, and nothing is shown. */
  run: HindsightRun | null;
  id: string;
  title: string;
  about: string;
  button: string;
  /** What it asks besides the run: a change is another run to it. */
  fields?: ReactNode;
  ask: (request: HindsightRequest, watch: JobWatch) => Promise<T>;
  /** The title with the answer's file. */
  heading: (got: T) => ReactNode;
  children: (got: T) => ReactNode;
}) {
  const { got, running, problem, job, start } = useAnswer<T, HindsightRun | null>(
    'hindsight',
    id,
    `Hindsight: ${title}`,
    run,
  );
  if (run === null) return null;
  return (
    <section aria-label={title}>
      {got === null ? <h2 className={styles.heading}>{title}</h2> : heading(got)}
      <p className={[styles.note, own.about].join(' ')}>{about}</p>
      {fields}
      {running ? (
        <PlannerProgress label={title} progress={job.progress} onCancel={job.cancel} />
      ) : (
        got === null && (
          <Button
            onClick={() => {
              start(run, (watch) => ask(untilItsEnd(run), watch));
            }}
          >
            {button}
          </Button>
        )
      )}
      {problem !== null && <PlannerError problem={problem} />}
      {got !== null && children(got)}
    </section>
  );
}
