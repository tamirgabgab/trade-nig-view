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
 * saved empty, the note is deleted. `focus` changes when the Day note button asks for it.
 */
export function DayNote({
  day,
  note,
  focus,
}: {
  day: string;
  /** The day's saved note; undefined: none yet. */
  note: JournalDay | undefined;
  focus: number;
}) {
  const save = useSaveJournalDay();
  const saved = note?.text ?? '';
  const [text, setText] = useState(saved);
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
            save(day, note?.revision ?? 0, text).then(
              (got) => {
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
