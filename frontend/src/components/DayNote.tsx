import { useEffect, useRef, useState } from 'react';

import { ApiError } from '../api/client.ts';
import { useSaveJournalDay, type JournalDay } from '../api/journal.ts';
import { Button } from './Button.tsx';
import { datesIn } from './calendar.ts';
import own from './DayNote.module.css';
import { format } from './formatNumber.ts';

const MAX_NOTE = 2_000;

/**
 * A day's note in the journal (XY4, ADR 0174): a few lines, saved to `app.db` with Save note;
 * saved empty, the note is deleted. `focus` changes when the Day note button asks for it. A save
 * is on the revision of the text it started from: a newer one saved elsewhere meanwhile is a 409,
 * never written over; unedited, the newer one is shown.
 */
export function DayNote({
  day,
  note,
  focus,
}: {
  day: string;
  /** The day's saved note (empty: deleted); undefined: never saved, or not read yet. */
  note: JournalDay | undefined;
  focus: number;
}) {
  const save = useSaveJournalDay();
  // The saved note the text started from (its revision is the one a save sends).
  const [base, setBase] = useState(note);
  const [text, setText] = useState(note?.text ?? '');
  const saved = base?.text ?? '';
  if (note !== undefined && note.revision !== base?.revision && text.trim() === saved) {
    setBase(note); // read later, or saved elsewhere: unedited, show it
    setText(note.text);
  }
  const [status, setStatus] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (focus === 0) return;
    box.current?.scrollIntoView({ block: 'nearest' });
    box.current?.focus();
  }, [focus]);
  const changed = text.trim() !== saved;
  return (
    <div className={own.note} role="group" aria-label={`Note of ${day}`}>
      <label className={own.stack}>
        Note of {datesIn(day)}
        <textarea
          ref={box}
          className={own.text}
          value={text}
          maxLength={MAX_NOTE}
          rows={3}
          onChange={(event) => {
            setText(event.target.value);
            setStatus(null);
          }}
        />
      </label>
      <div className={own.actions}>
        <Button
          size="sm"
          disabled={busy || !changed}
          onClick={() => {
            setBusy(true);
            save(day, base?.revision ?? 0, text).then(
              (got) => {
                setBase(got);
                setText(got.text);
                setStatus(got.text === '' ? 'Deleted' : 'Saved');
                setBusy(false);
              },
              (error: unknown) => {
                setStatus(
                  error instanceof ApiError && error.status === 409
                    ? 'Changed in another window: reopen the day to see that version.'
                    : `Not saved: ${error instanceof Error ? error.message : String(error)}`,
                );
                setBusy(false);
              },
            );
          }}
        >
          Save note
        </Button>
        <span className={own.hint} role="status">
          {status ??
            `${format(text.length, 'count')} of ${format(MAX_NOTE, 'count')} characters; empty deletes it`}
        </span>
      </div>
    </div>
  );
}
