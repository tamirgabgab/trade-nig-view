import { useEffect, type RefObject } from 'react';

/**
 * Holds the form of `field` while `refused.current` is true: a field whose typed value was refused
 * keeps the form from being sent with the value from before (UX2, as DateField). The listener is
 * on the form itself, so it runs before React's onSubmit (which listens at the root); the field
 * gets the focus back.
 */
export function useHeldSubmit(
  field: RefObject<HTMLInputElement | null>,
  refused: RefObject<boolean>,
): void {
  useEffect(() => {
    const input = field.current;
    const form = input?.form;
    if (!input || !form) return;
    const hold = (event: SubmitEvent) => {
      if (!refused.current) return;
      event.preventDefault();
      event.stopPropagation();
      input.focus();
    };
    form.addEventListener('submit', hold);
    return () => {
      form.removeEventListener('submit', hold);
    };
  }, [field, refused]);
}
