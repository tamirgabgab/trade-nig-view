import { useUiStore } from '../store/uiStore.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';

/** The question `askFirst` asks before an action (Settings › General › Confirm: Always). */
export function PendingAsk() {
  const ask = useUiStore((s) => s.ask);
  const setAsk = useUiStore((s) => s.setAsk);
  if (ask === null) return null;
  return (
    <ConfirmDialog
      title={ask.title}
      message={ask.message}
      confirmLabel={ask.confirmLabel}
      onCancel={() => {
        setAsk(null);
      }}
      onConfirm={() => {
        setAsk(null);
        ask.run();
      }}
    />
  );
}
