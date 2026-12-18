import { flushSync } from 'react-dom';

/**
 * Change the view inside a cross-fade (UT2, ADR 0182): the browser's View Transitions API, its
 * length `--duration-fast` (global.css). Instant without the API, under reduced motion (App's
 * `data-reduced` on the root, read here so the store imports no settings), in a hidden tab, or
 * when the view does not change.
 */
export function viewFade(changes: boolean, update: () => void): void {
  const root = document.documentElement;
  if (
    !changes ||
    typeof document.startViewTransition !== 'function' ||
    root.hasAttribute('data-reduced') ||
    document.visibilityState !== 'visible'
  ) {
    update();
    return;
  }
  // The new view's DOM must be in place when the callback returns: React renders it at once.
  document.startViewTransition(() => {
    flushSync(update);
  });
}
