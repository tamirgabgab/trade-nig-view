import { useUiStore } from '../store/uiStore.ts';
import { usePresence } from './usePresence.ts';
import { WatcherForm } from './WatcherForm.tsx';

/** The Create watcher dialog (NT2): its form mounts afresh on each opening. */
export function WatcherDialog() {
  const open = useUiStore((s) => s.modal === 'watcher');
  const { shown, attrs, key } = usePresence(open ? true : null);
  if (shown === null) return null;
  return <WatcherForm key={key} attrs={attrs} />;
}
