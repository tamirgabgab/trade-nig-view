import { useUiStore } from '../store/uiStore.ts';

/** Copy `text` and say so ("Copied …"), or say that the clipboard is out of reach. */
export async function copyText(text: string, shown = text): Promise<void> {
  try {
    // `navigator.clipboard` is missing outside a secure context (the app opened by its LAN IP).
    await navigator.clipboard.writeText(text);
    useUiStore.getState().showToast(`Copied ${shown}`);
  } catch {
    useUiStore.getState().showError(`Could not copy ${shown} (clipboard not available)`);
  }
}
