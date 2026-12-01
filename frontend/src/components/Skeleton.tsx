import styles from './Skeleton.module.css';

// Widths of the placeholder rows, so they read as text and not as a block.
const WIDTHS = ['60%', '100%', '85%', '70%', '92%', '55%'];

/**
 * A placeholder for content that takes a while (G0): grey rows where the text will be. It appears,
 * with its label for screen readers, only after 300 ms (`data-late`): a fast load shows nothing.
 */
export function Skeleton({ label, rows = 4 }: { label: string; rows?: number }) {
  return (
    <div className={styles.skeleton} role="status" data-late="">
      <span className="visually-hidden">{label}</span>
      {Array.from({ length: rows }, (_, i) => (
        <span
          key={i}
          className={styles.row}
          style={{ width: WIDTHS[i % WIDTHS.length] }}
          aria-hidden="true"
        />
      ))}
    </div>
  );
}
