import { useSymbolNote } from '../api/symbolNotes.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { amountsIn } from '../components/formatNumber.ts';
import day from '../day/Day.module.css';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Symbol.module.css';

/** The user's note on the symbol (QW6), edited in its own dialog. */
export function SymbolNote({ symbol }: { symbol: string }) {
  const note = useSymbolNote(symbol);
  return (
    <Card
      title="Your note"
      actions={
        <Button
          size="sm"
          onClick={() => {
            useUiStore.getState().openModal('symbolNote', symbol);
          }}
        >
          {note === undefined ? 'Add note' : 'Edit note'}
        </Button>
      }
    >
      {note === undefined ? (
        <p className={day.note}>None written.</p>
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
