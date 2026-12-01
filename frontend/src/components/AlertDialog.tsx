import { useUiStore } from '../store/uiStore.ts';
import { AlertForm } from './AlertForm.tsx';
import { usePresence } from './usePresence.ts';

/** The Create alert dialog (G8): its form mounts afresh, prefilled, on each opening. */
export function AlertDialog() {
  const open = useUiStore((s) => s.modal === 'alert');
  const { shown, attrs, key } = usePresence(open ? true : null);
  if (shown === null) return null;
  return <AlertForm key={key} attrs={attrs} />;
}
