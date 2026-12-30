import type { useEquityStore } from './equityStore.ts';
import type { usePlannerStore } from './plannerStore.ts';

/** Takes the plan another window typed since this one last wrote its own (DH9). With none it reads
 *  nothing: a stored plan's start is its own, and the one on screen may still follow Settings. */
export function takeNewest({
  getState,
  persist,
}:
  | Pick<typeof useEquityStore, 'getState' | 'persist'>
  | Pick<typeof usePlannerStore, 'getState' | 'persist'>): void {
  const { name = '', partialize, version } = persist.getOptions();
  const mine = JSON.stringify({ state: partialize?.(getState() as never), version });
  const kept = localStorage.getItem(name);
  if (kept !== null && kept !== mine) void persist.rehydrate();
}
