import { StickyNote } from 'lucide-react';

import { useSymbolNote } from '../api/symbolNotes.ts';
import styles from './SyntheticBadge.module.css';

/** A note icon beside a watchlist ticker that has a note (SA1); its tooltip is the note. */
export function SymbolNoteBadge({ symbol }: { symbol: string }) {
  const note = useSymbolNote(symbol);
  if (note === undefined) return null;
  return (
    <span className={styles.beside} title={note.note} aria-label={`Note: ${note.note}`}>
      <StickyNote size={12} aria-hidden="true" />
    </span>
  );
}
