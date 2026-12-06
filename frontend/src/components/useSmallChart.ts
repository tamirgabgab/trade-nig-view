import { useLayoutEffect, useState } from 'react';

import { SMALL_CHART } from '../store/chartDefaults.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

/** Under either size a chart is small (UX11): a one-line legend and no watermark; Settings ›
 *  Chart's threshold (600 × 420 px by default, DEF4), null: never small. */
export function isSmallChart(
  width: number,
  height: number,
  under: { width: number; height: number } | null = SMALL_CHART,
): boolean {
  return under !== null && (width < under.width || height < under.height);
}

/**
 * Whether the measured box (one chart of the grid) is small, kept live by a ResizeObserver; false
 * without ResizeObserver. The ref is a callback.
 */
export function useSmallChart() {
  const [element, setElement] = useState<HTMLElement | null>(null);
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  const under = useSettingsStore((s) => s.chart.smallChart);
  // Before the first paint too: a grid's new chart never shows its full legend for a frame.
  useLayoutEffect(() => {
    if (element === null || typeof ResizeObserver === 'undefined') return;
    const measure = () => {
      const { width, height } = element.getBoundingClientRect();
      if (width > 0 && height > 0) setSize({ width, height });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, [element]);
  return [setElement, size !== null && isSmallChart(size.width, size.height, under)] as const;
}
