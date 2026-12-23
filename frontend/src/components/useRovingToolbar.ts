import { useEffect, useLayoutEffect, type RefObject } from 'react';

/** The toolbar's stops: its buttons, past a menu's items, a group's arrow and a later round's. */
const STOPS = 'button:not([data-soon]):not([data-more])';

function stops(bar: HTMLElement): HTMLElement[] {
  return [...bar.querySelectorAll<HTMLElement>(STOPS)].filter(
    (e) => e.closest('[role="menu"]') === null,
  );
}

/**
 * A roving tabindex on a vertical toolbar (UX9, the drawing tools and the rail): one Tab stop, on
 * the button focused last; ↑/↓ move (wrapping), Home/End go to the first and the last, → opens
 * the menu of the button's group (its arrow, `data-more`, or the button's own).
 */
export function useRovingToolbar(ref: RefObject<HTMLElement | null>): void {
  // Every render: a button that came or went keeps one stop in the bar.
  useLayoutEffect(() => {
    const bar = ref.current;
    if (bar === null) return;
    const all = stops(bar);
    const current = all.find((e) => e.tabIndex === 0) ?? all[0];
    for (const e of all) e.tabIndex = e === current ? 0 : -1;
    for (const e of bar.querySelectorAll<HTMLElement>('[data-more]')) e.tabIndex = -1;
  });
  useEffect(() => {
    const bar = ref.current;
    if (bar === null) return;
    const onFocus = (event: FocusEvent) => {
      const all = stops(bar);
      if (!(event.target instanceof HTMLElement) || !all.includes(event.target)) return;
      for (const e of all) e.tabIndex = e === event.target ? 0 : -1;
    };
    const onKey = (event: KeyboardEvent) => {
      // A held modifier is another shortcut's (Alt+↓ is the watchlist's next): the plain keys only.
      if (event.altKey || event.ctrlKey || event.shiftKey || event.metaKey) return;
      const all = stops(bar);
      const at = all.findIndex((e) => e === event.target);
      if (at === -1) return;
      const item = all[at];
      let to: number | null = null;
      if (event.key === 'ArrowDown') to = (at + 1) % all.length;
      else if (event.key === 'ArrowUp') to = (at + all.length - 1) % all.length;
      else if (event.key === 'Home') to = 0;
      else if (event.key === 'End') to = all.length - 1;
      else if (event.key === 'ArrowRight' && item !== undefined) {
        const menu =
          item.getAttribute('aria-haspopup') === 'menu'
            ? item
            : // Its own group's arrow: a button straight in the bar has none.
              item.parentElement?.querySelector<HTMLElement>(':scope > [data-more]');
        if (menu == null) return;
        event.preventDefault();
        menu.click();
        return;
      }
      if (to === null) return;
      event.preventDefault();
      all[to]?.focus();
    };
    bar.addEventListener('focusin', onFocus);
    bar.addEventListener('keydown', onKey);
    return () => {
      bar.removeEventListener('focusin', onFocus);
      bar.removeEventListener('keydown', onKey);
    };
  }, [ref]);
}
