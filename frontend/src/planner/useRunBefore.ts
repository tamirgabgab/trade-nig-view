import { useState } from 'react';

import type { Headline } from '../store/plannerBaselineStore.ts';

interface HeadlineRun extends Headline {
  key: string;
}

/**
 * The headline of the run before the one shown (UI1): the last one of other inputs, so a run
 * repeated keeps its difference. A run that failed, or no results on screen (null), is no run.
 */
export function useRunBefore(shown: HeadlineRun | null): Headline | null {
  const [runs, setRuns] = useState<{ now: HeadlineRun | null; before: Headline | null }>({
    now: null,
    before: null,
  });
  if (shown !== null && shown.key !== runs.now?.key) {
    setRuns({ now: shown, before: runs.now });
  }
  return runs.before;
}
