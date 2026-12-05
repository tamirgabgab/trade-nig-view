import { useEffect, useRef } from 'react';

import { selectModalOpen, useUiStore } from '../store/uiStore.ts';

/**
 * Run `action` for key presses that `match`, anywhere on the page, while no modal dialog is open
 * (so dialogs never stack). The key's default is prevented. A chart's shortcut works on the chart
 * only; `anyView` ones (the palette, `?`, Alt+1–5) on every view (UX5).
 */
export function useGlobalHotkey(
  match: (event: KeyboardEvent) => boolean,
  action: (event: KeyboardEvent) => void,
  anyView = false,
): void {
  const blocked = useUiStore((s) => (anyView ? s.modal !== null : selectModalOpen(s)));
  const latest = useRef({ match, action });
  useEffect(() => {
    latest.current = { match, action };
  });
  useEffect(() => {
    if (blocked) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (!latest.current.match(event)) return;
      event.preventDefault();
      latest.current.action(event);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [blocked]);
}
