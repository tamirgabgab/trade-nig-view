import { useEffect, useRef, useState } from 'react';

import type { HindsightRequest, HindsightResult } from '../../api/hindsight.ts';
import { isStopped, type JobWatch } from '../../api/jobs.ts';
import type { HindsightForm } from '../../store/hindsightStore.ts';
import { problemOf, type PlannerProblem } from '../plannerProblem.tsx';
import { useJob } from '../useJob.ts';

/** A run on screen: what it was asked, the form it was asked with, and its answer. */
export interface HindsightRun {
  request: HindsightRequest;
  form: HindsightForm;
  result: HindsightResult;
}

/** The run's request until the run's own last day: a newer price would compare two plans. */
export const untilItsEnd = ({ request, result }: HindsightRun): HindsightRequest => ({
  ...request,
  end: result.end,
});

/** A background answer about something: dropped, or stopped on its way, once `now` is another. */
export function useAnswer<T, Of>(id: string, label: string, now: Of) {
  const [got, setGot] = useState<{ of: Of; answer: T } | null>(null);
  const [failed, setFailed] = useState<{ of: Of; problem: PlannerProblem } | null>(null);
  const [running, setRunning] = useState(false);
  const job = useJob(`planner:hindsight-${id}`, label, 'hindsight');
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
