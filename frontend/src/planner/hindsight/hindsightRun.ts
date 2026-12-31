import type { HindsightRequest, HindsightResult } from '../../api/hindsight.ts';
import type { HindsightForm } from '../../store/hindsightStore.ts';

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
