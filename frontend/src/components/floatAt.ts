import type { CSSProperties } from 'react';

const MARGIN = 8;

/** Where a floating box `width` wide opens (a field's calendar, a term's definition): under its
 *  opener, or over it when the window has no `room` below; inside the window either way (fixed: a
 *  scrolling sidebar or a dialog cannot clip it). */
export function floatAt(
  opener: Pick<DOMRect, 'top' | 'bottom' | 'right'>,
  width: number,
  room = 300,
): CSSProperties {
  const left = Math.min(Math.max(opener.right - width, MARGIN), window.innerWidth - width - MARGIN);
  const below = window.innerHeight - opener.bottom > room;
  return below
    ? { position: 'fixed', top: opener.bottom + MARGIN, bottom: 'auto', left, transform: 'none' }
    : {
        position: 'fixed',
        top: 'auto',
        bottom: window.innerHeight - opener.top + MARGIN,
        left,
        transform: 'none',
      };
}
