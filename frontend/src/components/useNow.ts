import { useEffect, useState } from 'react';

/** The current time, refreshed every `intervalMs` (null: read once, no timer). */
export function useNow(intervalMs: number | null): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    if (intervalMs === null) return;
    const tick = () => {
      setNow(new Date());
    };
    // A timer started late (EventTime turned relative) reads the time at once.
    tick();
    const id = window.setInterval(tick, intervalMs);
    return () => {
      window.clearInterval(id);
    };
  }, [intervalMs]);
  return now;
}
