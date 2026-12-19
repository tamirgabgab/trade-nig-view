import { useEffect, type RefObject } from 'react';

/**
 * Close an open popover on Esc (the focus back to its button) or a click outside it and its
 * button (UX8's InfoPopover, UT4's notification centre). It takes the focus when it opens.
 */
export function usePopoverDismiss(
  open: boolean,
  box: RefObject<HTMLElement | null>,
  button: RefObject<HTMLElement | null>,
  setOpen: (open: boolean) => void,
): void {
  useEffect(() => {
    if (!open) return;
    box.current?.focus();
    const close = (refocus: boolean) => {
      setOpen(false);
      if (refocus) button.current?.focus();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return;
      e.preventDefault(); // not the floating sidebar's Esc too (this listener captures: it runs first)
      close(true);
    };
    const onDown = (e: PointerEvent) => {
      const t = e.target;
      if (t instanceof Node && (box.current?.contains(t) || button.current?.contains(t))) return;
      close(false);
    };
    window.addEventListener('keydown', onKey, true);
    window.addEventListener('pointerdown', onDown);
    return () => {
      window.removeEventListener('keydown', onKey, true);
      window.removeEventListener('pointerdown', onDown);
    };
  }, [open, box, button, setOpen]);
}
