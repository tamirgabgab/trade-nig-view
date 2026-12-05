import { useEffect, useState } from 'react';

/** Under either size a chart is small (UX11): a one-line legend and no watermark. */
export const SMALL_CHART = { width: 600, height: 420 };

export function isSmallChart(width: number, height: number): boolean {
  return width < SMALL_CHART.width || height < SMALL_CHART.height;
}

/**
 * Whether the measured box (one chart of the grid) is small, kept live by a ResizeObserver; false
 * until it is measured, or without ResizeObserver. The ref is a callback.
 */
export function useSmallChart() {
  const [element, setElement] = useState<HTMLElement | null>(null);
  const [small, setSmall] = useState(false);
  useEffect(() => {
    if (element === null || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      const { width, height } = element.getBoundingClientRect();
      if (width > 0 && height > 0) setSmall(isSmallChart(width, height));
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, [element]);
  return [setElement, small] as const;
}
