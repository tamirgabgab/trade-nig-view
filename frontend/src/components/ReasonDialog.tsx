import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { Button } from './Button.tsx';
import confirm from './ConfirmDialog.module.css';
import shell from './ModalShell.module.css';
import { ModalShell } from './ModalShell.tsx';
import styles from './NameDialog.module.css';

/** The longest reason (the backend's limit). */
const MAX_REASON = 500;

/** Confirms the end of a rule or an account with the user's reason, which the failure log keeps
 *  (BT4): none, no confirmation. */
export function ReasonDialog({
  title,
  message,
  confirmLabel,
  onSubmit,
  onClose,
}: {
  title: string;
  message: string;
  /** Verb-first, e.g. "Retire the account". */
  confirmLabel: string;
  /** Rejects with the error to show; the dialog closes once it resolves. */
  onSubmit: (reason: string) => Promise<unknown>;
  onClose: () => void;
}) {
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  return (
    <ModalShell title={title} initialFocus={input} onClose={onClose} className={confirm.confirm}>
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          // React bubbles through portals: keep the submit from an enclosing form's handler.
          event.stopPropagation();
          setBusy(true);
          setError(null);
          onSubmit(reason.trim()).then(onClose, (e: unknown) => {
            setBusy(false);
            setError(errorText(e));
          });
        }}
      >
        <p>{message}</p>
        <label className={styles.label} htmlFor="reason-dialog-input">
          Why, in your words (the failure log keeps it)
        </label>
        <textarea
          id="reason-dialog-input"
          ref={input}
          className={shell.input}
          dir="auto"
          rows={3}
          required
          value={reason}
          maxLength={MAX_REASON}
          onChange={(event) => {
            setReason(event.target.value);
          }}
        />
        {error !== null && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
        <div className={confirm.actions}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="danger" filled type="submit" disabled={busy || reason.trim() === ''}>
            {confirmLabel}
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
