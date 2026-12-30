import { useUiStore } from '../store/uiStore.ts';
import { windowAddress } from '../store/windowRole.ts';

/** Held by the window that follows while it is open: there is one. */
export const FOLLOWER = 'chartlab-follower';

/** Opens the chart that follows the main window's (DH7), once. */
export async function openFollower(): Promise<void> {
  if ('locks' in navigator) {
    const { held } = await navigator.locks.query();
    if (held?.some((lock) => lock.name === FOLLOWER)) {
      useUiStore.getState().showToast('The window that follows the chart is open already');
      return;
    }
  }
  window.open(windowAddress('follow', '#/chart'), '_blank', 'popup,noopener');
}
