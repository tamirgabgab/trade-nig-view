import { useRef, useState } from 'react';

import {
  NOTE_CHARS,
  useSymbolNoteActions,
  useSymbolNotes,
  type SymbolNote,
} from '../api/symbolNotes.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import confirm from './ConfirmDialog.module.css';
import shell from './ModalShell.module.css';
import { ModalShell } from './ModalShell.tsx';
import styles from './NameDialog.module.css';
import { symbolName } from './symbolName.ts';
import { usePresence, type OverlayAttrs } from './usePresence.ts';

/** Write, change or delete a symbol's note (SA1), opened from the legend, the symbol card or
 *  the watchlist's menu. */
export function SymbolNoteDialog() {
  const symbol = useUiStore((s) => (s.modal === 'symbolNote' ? s.symbolSeed : null));
  const closeModal = useUiStore((s) => s.closeModal);
  const { shown, attrs, key } = usePresence(symbol);
  const notes = useSymbolNotes();
  // The form starts from the stored note: never before it is known (a save would overwrite it).
  if (shown === null || notes.data === undefined) return null;
  return (
    <NoteForm
      key={key}
      symbol={shown}
      stored={notes.data.get(shown)}
      attrs={attrs}
      onClose={() => {
        closeModal('symbolNote');
      }}
    />
  );
}

function NoteForm({
  symbol,
  stored,
  attrs,
  onClose,
}: {
  symbol: string;
  stored: SymbolNote | undefined;
  attrs: OverlayAttrs;
  onClose: () => void;
}) {
  const [text, setText] = useState(stored?.note ?? '');
  const save = useSymbolNoteActions(symbol);
  const ref = useRef<HTMLTextAreaElement>(null);
  const submit = (note: string) => {
    save.mutate(note, { onSuccess: onClose });
  };
  return (
    <ModalShell
      title={`Note on ${symbolName(symbol)}`}
      attrs={attrs}
      initialFocus={ref}
      onClose={onClose}
      className={confirm.confirm}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          submit(text);
        }}
      >
        <label className={styles.label} htmlFor="symbol-note">
          Your note, shown on the chart, the symbol card and the watchlist
        </label>
        <textarea
          id="symbol-note"
          ref={ref}
          className={shell.input}
          dir="auto"
          rows={5}
          value={text}
          maxLength={NOTE_CHARS}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
        {save.error !== null && (
          <p className={styles.error} role="alert">
            {save.error.message}
          </p>
        )}
        <div className={confirm.actions}>
          {stored !== undefined && (
            <Button
              disabled={save.isPending}
              onClick={() => {
                submit('');
              }}
            >
              Delete note
            </Button>
          )}
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={save.isPending}>
            Save note
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
