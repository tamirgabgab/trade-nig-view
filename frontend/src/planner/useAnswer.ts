import { useEffect, useRef, useState } from 'react';

import { isStopped, type JobWatch } from '../api/jobs.ts';
import type { PageTab } from '../routes.ts';
import { problemOf, type PlannerProblem } from './plannerProblem.tsx';
import { useJob } from './useJob.ts';

/** A background answer about something: dropped, or stopped on its way, once `now` is another.
 *  `tab` is the Planner's that shows it. */
export function useAnswer<T, Of>(tab: PageTab<'planner'>, id: string, label: string, now: Of) {
  const [got, setGot] = useState<{ of: Of; answer: T } | null>(null);
  const [failed, setFailed] = useState<{ of: Of; problem: PlannerProblem } | null>(null);
  const [running, setRunning] = useState(false);
  const job = useJob(`planner:${tab}-${id}`, label, tab);
  const asked = useRef<{ of: Of; stop: () => void } | null>(null);
  useEffect(() => {
    if (asked.current !== null && asked.current.of !== now) asked.current.stop();
  }, [now]);
  const start = (of: Of, ask: (watch: JobWatch) => Promise<T>) => {
    setRunning(true);
    setFailed(null);
    const mine = { of, stop: job.cancel };
    asked.current = mine;
    /** The end of this one, unless another was asked meanwhile: that one goes on. */
    const end = (ok: boolean, then?: () => void) => {
      if (asked.current !== mine) return;
      asked.current = null;
      job.finish(ok);
      setRunning(false);
      then?.();
    };
    ask(job.watch()).then(
      (answer) => {
        end(true, () => {
          setGot({ of, answer });
        });
      },
      (cause: unknown) => {
        end(false, () => {
          if (!isStopped(cause)) setFailed({ of, problem: problemOf(cause) });
        });
      },
    );
  };
  return {
    got: got?.of === now ? got.answer : null,
    problem: failed?.of === now ? failed.problem : null,
    running,
    job,
    start,
  };
}
