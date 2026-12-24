import { hashKey } from '@tanstack/react-query';
import type { KeyboardEvent } from 'react';

import type { Slot } from '../store/plannerStore.ts';

/** What the results on screen ran with: the requests sent, as a key (equal for the same values,
 *  whatever their order). `slot`: the option they were of, where results stay while another option
 *  is on screen (Withdraw). */
export interface Ran {
  key: string;
  slot: Slot | null;
}

export const ranWith = (requests: unknown, slot: Slot | null = null): Ran => ({
  key: hashKey([requests]),
  slot,
});

/** Ctrl+Enter (⌘ on a Mac) in any field of a form runs it: a number or a date that was typed is
 *  taken by the field's own Enter first, and a refused one holds the form. */
export function runOnCtrlEnter(event: KeyboardEvent<HTMLFormElement>) {
  if (event.key !== 'Enter' || !(event.ctrlKey || event.metaKey) || event.defaultPrevented) return;
  event.preventDefault();
  const run = event.currentTarget.querySelector<HTMLButtonElement>('button[type="submit"]');
  if (run?.disabled === false) event.currentTarget.requestSubmit(run);
}
