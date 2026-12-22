import styles from './Portfolio.module.css';

/** What a tax estimate leaves out (the backend's list), folded. */
export function NotComputed({ items }: { items: readonly string[] }) {
  return (
    <details>
      <summary className={styles.note}>Not computed</summary>
      <ul className={styles.list}>
        {items.map((n) => (
          <li key={n}>{n}</li>
        ))}
      </ul>
    </details>
  );
}
