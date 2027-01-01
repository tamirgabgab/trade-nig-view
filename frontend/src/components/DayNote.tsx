import { useEffect, useRef, useState } from 'react';

import { ApiError } from '../api/client.ts';
import { useSaveJournalDay, type JournalDay } from '../api/journal.ts';
import { onPhone } from '../store/onPhone.ts';
import { useNoteDrafts, type NoteDrafts } from '../store/noteDraftStore.ts';
import { Button } from './Button.tsx';
import { datesIn } from './calendar.ts';
import own from './DayNote.module.css';
import { amountsIn, format } from './formatNumber.ts';

const MAX_NOTE = 2_000;

/**
 * A day's note in the journal (XY4, ADR 0175): a few lines, saved to `app.db` with Save note;
 * saved empty, the note is deleted. `focus` changes when the Day note button asks for it. A save
 * is on the revision of the text it started from: a newer one saved elsewhere meanwhile is a 409,
 * never written over; unedited, the newer one is shown. Text not saved yet is kept while the app
 * is open, so another day and back does not lose it.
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
  const [kept] = useState(() => useNoteDrafts.getState()[day]);
  // The saved note the text started from (its revision is the one a save sends).
  const [base, setBase] = useState(kept === undefined ? note : kept.base);
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState(kept?.text ?? note?.text ?? '');
  const saved = base?.text ?? '';
  if (!busy && note !== undefined && note.revision !== base?.revision && text.trim() === saved) {
    setBase(note); // read later, or saved elsewhere: unedited, show it
    setText(note.text);
  }
  const [status, setStatus] = useState<string | null>(null);
  // Its amounts hidden like the rest (QW5) until it is written in; no key reaches the dots.
  const [writing, setWriting] = useState(false);
  const shown = writing ? text : amountsIn(text);
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (focus === 0) return;
    box.current?.scrollIntoView({ block: 'nearest' });
    box.current?.focus();
  }, [focus]);
  const changed = text.trim() !== saved;
  const keep = (draft: NoteDrafts[string]) => {
    useNoteDrafts.setState({ [day]: draft });
  };
  return (
    <div className={own.note} role="group" aria-label={`Note of ${day}`}>
      <label className={own.stack}>
        Note of {datesIn(day)}
        <textarea
          ref={box}
          className={own.text}
          value={shown}
          readOnly={shown !== text || onPhone()}
          onFocus={() => {
            setWriting(true);
          }}
          onBlur={() => {
            setWriting(false);
          }}
          maxLength={MAX_NOTE}
          rows={3}
          onChange={(event) => {
            const typed = event.target.value;
            setText(typed);
            setStatus(null);
            keep(typed.trim() === saved ? undefined : { base, text: typed });
          }}
        />
      </label>
      <div data-edits="" className={own.actions}>
        <Button
          size="sm"
          disabled={busy || !changed}
          onClick={() => {
            setBusy(true);
            save(day, base?.revision ?? 0, text).then(
              (got) => {
                // What was typed while the save was on its way stays, on the version just saved.
                const draft = useNoteDrafts.getState()[day];
                const more = draft !== undefined && draft.text !== text;
                keep(more ? { base: got, text: draft.text } : undefined);
                setBase(got);
                setText((now) => (now === text ? got.text : now));
                setStatus(got.text === '' ? 'Deleted' : 'Saved');
                setBusy(false);
              },
              (error: unknown) => {
                const newer = error instanceof ApiError && error.status === 409;
                if (newer) keep(undefined); // reopened, the day shows the newer version
                setStatus(
                  newer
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
