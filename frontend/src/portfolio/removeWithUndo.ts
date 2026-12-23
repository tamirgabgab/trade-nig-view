import { errorText } from '../api/client.ts';
import { useUiStore } from '../store/uiStore.ts';

/** Deletes a row and offers it back. The promises tell it, not a mutation's own callbacks: those are
 *  dropped once the row that asked is off the screen, as a deleted one is (RM11). */
export function removeWithUndo(
  said: string,
  remove: () => Promise<unknown>,
  undo: () => Promise<unknown>,
): void {
  const { showToast, showError } = useUiStore.getState();
  const failed = (e: unknown) => {
    showError(errorText(e));
  };
  remove().then(() => {
    showToast(said, () => {
      undo().catch(failed);
    });
  }, failed);
}
