import { hashKey } from '@tanstack/react-query';
import type { KeyboardEvent } from 'react';

import { isRunKey } from '../components/runKey.ts';
import { useEquityStore } from '../store/equityStore.ts';
import { useIssuerStore } from '../store/issuerStore.ts';
import type { Slot } from '../store/plannerStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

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

/** What a request reads beside the tab's own form. A tab that builds requests calls it, so a change
 *  in one renders it again with the request it would send now. */
export function useRequestSources(): void {
  useSettingsStore((s) => s.planner);
  useSettingsStore((s) => s.equity);
  useIssuerStore((s) => s.issuers);
  useEquityStore();
}

/** Ctrl+Enter in any field of a form runs it; a refused value holds the form. */
export function runOnCtrlEnter(event: KeyboardEvent<HTMLFormElement>) {
  if (!isRunKey(event)) return;
  event.preventDefault();
  const run = event.currentTarget.querySelector<HTMLButtonElement>('button[type="submit"]');
  if (run?.disabled === false) event.currentTarget.requestSubmit(run);
}
