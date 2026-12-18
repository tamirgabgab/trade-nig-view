import { useEffect, useLayoutEffect, useRef } from 'react';

/** Marks each `[data-line]` under `box` that is wider than its own box at its own size. */
function fit(box: HTMLElement): void {
  for (const line of box.querySelectorAll<HTMLElement>('[data-line]')) {
    delete line.dataset['fit'];
    if (line.scrollWidth > line.clientWidth + 1) line.dataset['fit'] = 'small';
  }
}

/**
 * Key numbers on one line (UT1): under the returned ref's element, each value marked `data-line`
 * (`white-space: nowrap` in its CSS) gets `data-fit="small"` when it is wider than its box, and
 * its CSS steps it down one text size there (and lets it wrap as a last resort, never an ellipsis
 * on a number). Measured before paint at every render (a value may have changed) and when the box
 * resizes; always at the base size first, so a value does not swing between the two sizes.
 */
export function useFitLine<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useLayoutEffect(() => {
    if (ref.current !== null) fit(ref.current);
  });
  useEffect(() => {
    const box = ref.current;
    if (box === null || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      fit(box);
    });
    observer.observe(box);
    return () => {
      observer.disconnect();
    };
  }, []);
  return ref;
}
