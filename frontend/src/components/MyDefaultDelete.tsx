import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';

/** A Delete button that asks first and offers Undo. */
export function MyDefaultDelete({
  name,
  forget,
  restore,
}: {
  name: string;
  forget: () => void;
  restore: () => void;
}) {
  const showToast = useUiStore((s) => s.showToast);
  return (
    <Button
      variant="danger"
      aria-label={`Delete my default: ${name}`}
      onClick={() => {
        askFirst({
          title: `Delete my default for ${name}?`,
          message: 'Undo in the next message puts it back.',
          confirmLabel: 'Delete my default',
          run: () => {
            forget();
            showToast(`Deleted my default: ${name}.`, restore);
          },
        });
      }}
    >
      Delete
    </Button>
  );
}
