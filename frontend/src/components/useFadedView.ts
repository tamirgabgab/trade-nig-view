import { useLayoutEffect, useState } from 'react';
import { flushSync } from 'react-dom';

import { useUiStore, type View } from '../store/uiStore.ts';

/**
 * The view to render (UT2, ADR 0182): the store's, reached through a cross-fade, the browser's View
 * Transitions API at `--duration-fast` (global.css). The store changes at once (the address, Back
 * and every guard read it); only the rendering follows. Instant without the API, under reduced
 * motion (App's `data-reduced`) or in a hidden tab. The callback reads the newest view, so two
 * quick changes end on the second.
 */
export function useFadedView(): View {
  const view = useUiStore((s) => s.view);
  const [shown, setShown] = useState(view);
  useLayoutEffect(() => {
    if (view === shown) return;
    const update = () => {
      setShown(useUiStore.getState().view);
    };
    if (
      typeof document.startViewTransition !== 'function' ||
      document.documentElement.hasAttribute('data-reduced') ||
      document.visibilityState !== 'visible'
    ) {
      update();
      return;
    }
    // The new view's DOM must be in place when the callback returns: React renders it at once.
    document.startViewTransition(() => {
      flushSync(update);
    });
  }, [view, shown]);
  return shown;
}
