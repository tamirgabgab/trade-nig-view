import type { PracticeQuery } from '../api/practice.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useDebounced } from './lab/useDebounced.ts';

/** The practice running, up to the replay's cursor (settled: playing asks once a pause), or null. */
export function usePracticeQuery(): PracticeQuery | null {
  const session = usePracticeStore((s) => s.session);
  const orders = usePracticeStore((s) => s.orders);
  const cursor = useDebounced(
    useReplayStore((s) => s.cursor),
    250,
  );
  const strategy = useStrategyStore((s) => s.current?.strategy);
  const settings = useStrategyStore((s) => s.settings);
  // A practice needs two bars: an order on its first one fills at the next.
  if (session === null || cursor === null || cursor === session.start || strategy === undefined) {
    return null;
  }
  return {
    symbol: session.symbol,
    interval: session.interval,
    strategy,
    settings,
    start: session.start,
    cursor,
    orders,
    compare: false,
  };
}
