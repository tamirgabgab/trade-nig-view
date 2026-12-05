import { useEffect } from 'react';

import { useUiStore, type View } from '../store/uiStore.ts';
import { useBackCloses } from './useBackCloses.ts';

/**
 * Esc and Back close a side panel (UX6, UX9): `onClose` runs on Escape pressed while the panel's `view` is on
 * screen (a hidden page stays mounted), unless a dialog over it, a menu or a field took the key
 * first (`defaultPrevented`). The panel's own close gives the focus back to the button that
 * opened it.
 */
export function useEscape(onClose: () => void, view: View): void {
  useBackCloses(onClose);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return;
      if (useUiStore.getState().view !== view) return;
      e.preventDefault();
      onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
    };
  }, [onClose, view]);
}
