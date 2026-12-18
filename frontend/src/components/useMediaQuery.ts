import { useCallback, useSyncExternalStore } from 'react';

/** Below this width the watchlist floats over the chart instead of taking a column (1024 px and
 *  up keep it docked, UX11). */
export const NARROW_QUERY = '(max-width: 1023px)';

/** Below this width the side panel neither widens nor splits (UT3): it floats, or (1024–1099 px)
 *  stays at most 280 px. */
export const NO_SPLIT_QUERY = '(max-width: 1099px)';

/** Whether a CSS media query matches, kept live. False where matchMedia is missing (jsdom). */
export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      if (typeof window.matchMedia !== 'function') return () => undefined;
      const list = window.matchMedia(query);
      list.addEventListener('change', onChange);
      return () => {
        list.removeEventListener('change', onChange);
      };
    },
    [query],
  );
  return useSyncExternalStore(
    subscribe,
    () => typeof window.matchMedia === 'function' && window.matchMedia(query).matches,
  );
}
