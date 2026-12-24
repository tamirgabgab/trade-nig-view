import type { KeyboardEvent } from 'react';

/** Ctrl+Enter (⌘ on a Mac) in a field of a form or a section (UI1): run it. A number or a date
 *  that was typed is taken by the field's own Enter first; a field that took the key for itself
 *  (`preventDefault`) and a dialog over the form, drawn inside it or not, keep theirs. */
export function isRunKey(event: KeyboardEvent<HTMLElement>): boolean {
  if (event.key !== 'Enter' || !(event.ctrlKey || event.metaKey) || event.defaultPrevented) {
    return false;
  }
  const [form, target] = [event.currentTarget, event.target as HTMLElement];
  const dialog = target.closest('[role="dialog"], [role="alertdialog"]');
  return form.contains(target) && (dialog === null || !form.contains(dialog));
}
