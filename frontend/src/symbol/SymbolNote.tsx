import { useSymbolNotes } from '../api/symbolNotes.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { amountsIn } from '../components/formatNumber.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import day from '../day/Day.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Symbol.module.css';

/** The user's note on the symbol (QW6), edited in its own dialog. */
export function SymbolNote({ symbol }: { symbol: string }) {
  const { data, error } = useSymbolNotes();
  const note = data?.get(symbol);
  return (
    <Card
      title="Your note"
      actions={
        data !== undefined && (
          <Button
            data-edits=""
            size="sm"
            onClick={() => {
              useUiStore.getState().openModal('symbolNote', symbol);
            }}
          >
            {note === undefined ? 'Add note' : 'Edit note'}
          </Button>
        )
      }
    >
      <Failed error={error} what="The note could not be read" />
      {note === undefined ? (
        data === undefined ? (
          error === null && <Skeleton label="Reading the note…" />
        ) : (
          <p className={day.note}>None written.</p>
        )
      ) : (
        <>
          <p className={styles.text} dir="auto">
            {amountsIn(note.note)}
          </p>
          <p className={day.note}>Updated {formatDay(note.updated_at.slice(0, 10))}</p>
        </>
      )}
    </Card>
  );
}
