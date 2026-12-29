import { useEffect } from 'react';
import { create } from 'zustand';

/**
 * The chart loads with its first visit, as every page does, and not under a page opened first
 * (DH2, ADR 0292): its bars are most of what a page downloaded. What needs them from a page (the
 * bars as a CSV, an earlier period, an alert on the chart) asks for it here.
 */
export const useChartLoad = create<{
  /** Something on a page asked for the chart: App mounts it. */
  wanted: boolean;
  /** The chart had its bars once, or could not have them. */
  ready: boolean;
}>()(() => ({ wanted: false, ready: false }));

/** Runs `act` when the chart is ready: now, or once it has loaded. */
export function withChart(act: () => void): void {
  if (useChartLoad.getState().ready) {
    act();
    return;
  }
  const stop = useChartLoad.subscribe((s) => {
    if (!s.ready) return;
    stop();
    act();
  });
  useChartLoad.setState({ wanted: true });
}

/** Whether the chart is ready, asking for it while `needed`. */
export function useChartReady(needed: boolean): boolean {
  useEffect(() => {
    if (needed) useChartLoad.setState({ wanted: true });
  }, [needed]);
  return useChartLoad((s) => s.ready);
}
