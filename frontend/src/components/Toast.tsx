import { useEffect } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import styles from './Toast.module.css';
import { usePresence } from './usePresence.ts';

/** A toast stays this long unless dismissed or undone. */
const TOAST_MS = 5000;

/** Bottom-centre notice, with Undo when the action can be undone (removing an indicator), or
 * Show when a long run is done elsewhere (UX6). */
export function Toast() {
  const toast = useUiStore((s) => s.toast);
  const dismiss = useUiStore((s) => s.dismissToast);
  const { shown, attrs } = usePresence(toast);

  // In a hidden tab the toast waits: it counts as shown, and its time runs, once the tab is seen.
  useEffect(() => {
    if (toast === null) return;
    let timer: number | undefined;
    const start = () => {
      if (document.hidden || timer !== undefined) return;
      toast.shown?.();
      timer = window.setTimeout(dismiss, TOAST_MS);
    };
    start();
    document.addEventListener('visibilitychange', start);
    return () => {
      document.removeEventListener('visibilitychange', start);
      window.clearTimeout(timer);
    };
  }, [toast, dismiss]);

  if (shown === null) return null;
  return (
    <div className={styles.toast} role="status" {...attrs} key={shown.seq}>
      <span>{shown.message}</span>
      {shown.action !== null && (
        <button
          type="button"
          className={styles.undo}
          onClick={() => {
            shown.action?.run();
            dismiss();
          }}
        >
          {shown.action.label}
        </button>
      )}
      <span
        className={styles.timer}
        style={{ animationDuration: `${String(TOAST_MS)}ms` }}
        aria-hidden="true"
      />
    </div>
  );
}
