import { StickyNote } from 'lucide-react';

import styles from './SyntheticBadge.module.css';

/** A note icon beside a watchlist ticker that has a note (SA1); its tooltip is the note. */
export function SymbolNoteBadge({ note }: { note: string | undefined }) {
  if (note === undefined) return null;
  return (
    <span className={styles.beside} role="img" title={note} aria-label={`Note: ${note}`}>
      <StickyNote size={12} aria-hidden="true" />
    </span>
  );
}
