import { useEffect, useRef, useState } from 'react';
import type { JobProgress, JobWatch } from '../api/jobs.ts';

/**
 * A background run's progress and its stop (M8): `watch()` gives the next run its signal and
 * progress handler, stopping the one before; leaving the page stops it too.
 */
export function useJob() {
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const controller = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      controller.current?.abort();
    },
    [],
  );
  const watch = (): JobWatch => {
    controller.current?.abort();
    const next = new AbortController();
    controller.current = next;
    setProgress(null);
    return {
      signal: next.signal,
      onProgress: (moved) => {
        if (controller.current === next) setProgress(moved);
      },
    };
  };
  const cancel = () => {
    controller.current?.abort();
  };
  return { progress, watch, cancel };
}
