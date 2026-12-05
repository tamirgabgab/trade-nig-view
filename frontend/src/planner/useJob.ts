import { useRef, useState } from 'react';

import type { JobProgress, JobWatch } from '../api/jobs.ts';
import { useJobStore } from '../store/jobStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/**
 * A background run's progress and its stop (M8): `watch()` gives the next run its signal and
 * progress handler, stopping the one before. It goes on when the page is left (UX6): the top bar
 * shows it (`id`, `label`) and a "done" toast takes you back to `tab`; a loaded scenario, which
 * starts the tabs again, stops it.
 */
export function useJob(id: string, label: string, tab: string) {
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const controller = useRef<AbortController | null>(null);
  const watch = (): JobWatch => {
    controller.current?.abort();
    const next = new AbortController();
    controller.current = next;
    setProgress(null);
    const loads = usePlannerStore.getState().loads;
    const jobs = useJobStore.getState();
    const run = (pct: number | null, left: number | null) => {
      jobs.track({
        id,
        label,
        pct,
        left,
        show: () => {
          useUiStore.getState().openPage('planner', tab);
        },
        here: () => {
          const ui = useUiStore.getState();
          return ui.view === 'planner' && ui.pageTabs.planner === tab;
        },
      });
    };
    run(null, null);
    return {
      signal: next.signal,
      onProgress: (moved) => {
        if (usePlannerStore.getState().loads !== loads) next.abort();
        if (controller.current !== next) return;
        setProgress(moved);
        run(moved.donePct, moved.leftSeconds);
      },
    };
  };
  const cancel = () => {
    controller.current?.abort();
  };
  /** The whole run settled (the job and the requests beside it): off the top bar, and "done"
   *  toasted elsewhere when `ok`. A job still going (another request failed) is stopped. */
  const finish = (ok: boolean) => {
    const current = controller.current;
    if (current === null) return;
    current.abort();
    controller.current = null;
    useJobStore.getState().end(id, ok ? `${label} done` : null);
  };
  return { progress, watch, cancel, finish };
}
