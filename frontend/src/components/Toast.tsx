import { X } from 'lucide-react';
import { useEffect } from 'react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { amountsIn } from './formatNumber.ts';
import styles from './Toast.module.css';
import { usePresence } from './usePresence.ts';

/** A toast with Undo or Show stays at least this long, whatever Settings › General says. */
const ACTION_MS = 5000;

/** Bottom-centre notice, with Undo when the action can be undone (removing an indicator), or
 * Show when a long run is done elsewhere (UX6). It stays Settings › General's time (DEF3), or
 * until closed with its × button. */
export function Toast() {
  const toast = useUiStore((s) => s.toast);
  const dismiss = useUiStore((s) => s.dismissToast);
  const seconds = useSettingsStore((s) => s.general.toastSeconds);
  const { shown, attrs } = usePresence(toast);
  const ms = (t: typeof toast) =>
    seconds === null ? null : Math.max(seconds * 1000, t?.action ? ACTION_MS : 0);
  const stay = ms(toast);

  // In a hidden tab the toast waits: it counts as shown, and its time runs, once the tab is seen.
  useEffect(() => {
    if (toast === null) return;
    let timer: number | undefined;
    const start = () => {
      if (document.hidden || timer !== undefined) return;
      toast.shown?.();
      if (stay !== null) timer = window.setTimeout(dismiss, stay);
    };
    start();
    document.addEventListener('visibilitychange', start);
    return () => {
      document.removeEventListener('visibilitychange', start);
      window.clearTimeout(timer);
    };
  }, [toast, dismiss, stay]);

  if (shown === null) return null;
  return (
    <div className={styles.toast} role="status" {...attrs} key={shown.seq}>
      <span>{amountsIn(shown.message)}</span>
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
      {ms(shown) === null ? (
        <button type="button" className={styles.close} aria-label="Close" onClick={dismiss}>
          <X size={14} />
        </button>
      ) : (
        <span
          className={styles.timer}
          style={{ animationDuration: `${String(ms(shown))}ms` }}
          aria-hidden="true"
        />
      )}
    </div>
  );
}
