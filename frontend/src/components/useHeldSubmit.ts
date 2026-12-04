import { useEffect, type RefObject } from 'react';

/** Set on a field whose typed value was refused (`data-refused`): its form and actions wait. */
const REFUSED = '[data-refused]';

/**
 * Holds the form of `field` while it is marked refused: a field whose typed value was refused
 * keeps the form from being sent with the value from before (UX2, as DateField). The listener is
 * on the form itself, so it runs before React's onSubmit (which listens at the root); the field
 * gets the focus back.
 */
export function useHeldSubmit(field: RefObject<HTMLInputElement | null>): void {
  useEffect(() => {
    const input = field.current;
    const form = input?.form;
    if (!input || !form) return;
    const hold = (event: SubmitEvent) => {
      if (!input.matches(REFUSED)) return;
      event.preventDefault();
      event.stopPropagation();
      input.focus();
    };
    form.addEventListener('submit', hold);
    return () => {
      form.removeEventListener('submit', hold);
    };
  }, [field]);
}

/**
 * The same hold for an action outside a form (UX2): true, with the focus on the field, when a
 * field in `panel` shows a refused value, so the action does not run on the value from before.
 */
export function heldBy(panel: Element | null): boolean {
  const field = panel?.querySelector<HTMLElement>(REFUSED);
  field?.focus();
  return field != null;
}
