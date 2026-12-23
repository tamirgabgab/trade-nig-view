import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type { AlertBody } from '../api/alerts.ts';
import type { Interval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { EXPRESSIONS_KEY } from '../api/expressions.ts';
import { type MachineBody, useMachine } from '../api/machine.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useDebounced } from './lab/useDebounced.ts';
import { type MachineDraft, toMachine } from './machineDraft.ts';
import { fits } from './machineText.ts';

export type WatcherRule = Extract<AlertBody['rule'], { kind: 'watcher' }>;

/**
 * How often a machine that is being written reaches each of its states on `symbol` (LK15), once it
 * has stopped changing: up to a bar replay's cursor while one is on. While it is not whole there
 * are no counts, and `error` says why. `rule`: its watcher's, but for the machine.
 */
export function useDraftMachine(
  draft: MachineDraft,
  interval: Interval,
  symbol: string,
  rule: WatcherRule,
) {
  const settled = useDebounced(draft, 400);
  const whole = useQuery({
    queryKey: [...EXPRESSIONS_KEY, 'machine', interval, settled],
    queryFn: () => toMachine(settled, interval),
    placeholderData: keepPreviousData,
    retry: false,
    staleTime: Infinity,
  });
  const cursor = useReplayStore((s) => (s.mode === 'on' && s.symbol === symbol ? s.cursor : null));
  const charted = useChartStore((s) => s.interval);
  const body =
    whole.data === undefined
      ? null
      : ({
          symbol,
          of: { kind: 'draft', rule: { ...rule, machine: whole.data } },
          replay: cursor === null ? null : { time: barSeconds(cursor), interval: charted },
        } satisfies MachineBody);
  const read = useMachine(body, false);
  const error = whole.error ?? read.error;
  const coverage = body === null ? undefined : read.data?.coverage;
  const waits =
    JSON.stringify(draft) !== JSON.stringify(settled) ||
    whole.isPlaceholderData ||
    read.isPlaceholderData;
  return {
    /** What is asked of it (null: it changes, or it is not whole). */
    body: waits || error !== null ? null : body,
    coverage: coverage !== undefined && fits(draft, coverage.states) ? coverage : null,
    /** The counts are of the machine as it was. */
    waits,
    error: error === null ? null : errorText(error),
  };
}
