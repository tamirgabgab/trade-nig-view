import { useEffect } from 'react';

/**
 * Esc closes a side panel (UX6): `onClose` runs on Escape pressed anywhere in the window, unless a
 * dialog over it, a menu or a field took the key first (`defaultPrevented`). The panel's own close
 * gives the focus back to the button that opened it.
 */
export function useEscape(onClose: () => void): void {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return;
      e.preventDefault();
      onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
    };
  }, [onClose]);
}
