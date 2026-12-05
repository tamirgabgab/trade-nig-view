import { useEffect, useRef } from 'react';

import { openOverlay } from '../routes.ts';

/**
 * Back closes an overlay (UX9): while mounted, a modal dialog or a side panel has a history entry
 * of its own, so the first Back runs `onClose` and stays in place. Closed another way (Esc, ×),
 * its entry is taken back.
 */
export function useBackCloses(onClose: () => void): void {
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });
  useEffect(
    () =>
      openOverlay(() => {
        close.current();
      }),
    [],
  );
}
