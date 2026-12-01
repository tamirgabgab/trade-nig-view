import { useEffect, useState } from 'react';

/**
 * The rendered height of a box with its margins, in CSS pixels (`fallback` until it is measured,
 * or without ResizeObserver); the ref is a callback, so a box that mounts later is measured.
 */
export function useBoxHeight(fallback: number) {
  const [element, setElement] = useState<HTMLElement | null>(null);
  const [height, setHeight] = useState(fallback);
  useEffect(() => {
    if (element === null || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      const style = getComputedStyle(element);
      const outer =
        element.getBoundingClientRect().height +
        parseFloat(style.marginTop) +
        parseFloat(style.marginBottom);
      if (outer > 0) setHeight(Math.ceil(outer));
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, [element]);
  return [setElement, height] as const;
}
