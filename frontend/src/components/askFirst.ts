import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore, type Ask } from '../store/uiStore.ts';

/** Settings › General › Confirm (DEF3, ADR 0122): under Always, a single removal, a reset or a
 *  load asks first (`PendingAsk` shows the question); otherwise it runs at once. Undo stays. */
export function askFirst(ask: Ask): void {
  if (useSettingsStore.getState().general.confirm === 'always') useUiStore.getState().setAsk(ask);
  else ask.run();
}

/** The question for removing one named thing. */
export const removeAsk = (label: string, run: () => void): Ask => ({
  title: `Remove ${label}?`,
  message: 'Undo in the next message puts it back.',
  confirmLabel: `Remove ${label}`,
  run,
});
