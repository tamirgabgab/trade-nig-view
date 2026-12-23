import { StickyNote } from 'lucide-react';

import { useSymbolNote } from '../api/symbolNotes.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './LegendOHLC.module.css';
import { symbolName } from './symbolName.ts';

/** The symbol's note on the chart's legend (SA1): one line, cut with …; a click edits it. */
export function SymbolNoteLine({ symbol }: { symbol: string }) {
  const note = useSymbolNote(symbol);
  if (note === undefined) return null;
  return (
    <button
      type="button"
      className={styles.note}
      dir="auto"
      title={`${note.note}\n\nClick to edit the note`}
      aria-label={`Edit the note on ${symbolName(symbol)}`}
      data-testid="symbol-note"
      onClick={() => {
        useUiStore.getState().openModal('symbolNote', symbol);
      }}
    >
      <StickyNote size={12} aria-hidden="true" />
      <span>{note.note}</span>
    </button>
  );
}
