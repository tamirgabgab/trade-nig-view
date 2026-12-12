import { useRef } from 'react';

import styles from './ConfirmDialog.module.css';
import { ModalShell } from './ModalShell.tsx';
import { Button } from './Button.tsx';

interface ConfirmDialogProps {
  title: string;
  message: string;
  /** Verb-first label of the destructive button, e.g. "Remove 4 indicators". */
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
  /** A second way to go on, between Cancel and the confirmation (LP5). */
  alternative?: { label: string; onSelect: () => void } | undefined;
}

/** Modal confirmation for a bulk or irreversible action; Cancel has the focus, Esc cancels. */
export function ConfirmDialog({
  title,
  message,
  confirmLabel,
  onConfirm,
  onCancel,
  alternative,
}: ConfirmDialogProps) {
  const cancelRef = useRef<HTMLButtonElement>(null);
  return (
    <ModalShell
      title={title}
      role="alertdialog"
      closeButton={false}
      className={styles.confirm}
      initialFocus={cancelRef}
      onClose={onCancel}
    >
      <p className={styles.message}>{message}</p>
      <div className={styles.actions}>
        <Button ref={cancelRef} onClick={onCancel}>
          Cancel
        </Button>
        {alternative !== undefined && (
          <Button onClick={alternative.onSelect}>{alternative.label}</Button>
        )}
        <Button variant="danger" filled onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </ModalShell>
  );
}
