import styles from './Brand.module.css';

/** ChartLab's mark: three candles stepping up (drawn like a Lucide icon), and its name. */
export function Brand() {
  return (
    <span className={styles.brand}>
      <svg
        className={styles.mark}
        viewBox="0 0 24 24"
        width="20"
        height="20"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M5 10v10M12 6v12M19 2v10" />
        <rect x="3" y="12" width="4" height="5" rx="1" />
        <rect x="10" y="8" width="4" height="6" rx="1" />
        <rect x="17" y="4" width="4" height="5" rx="1" fill="currentColor" />
      </svg>
      <span className={styles.name}>ChartLab</span>
    </span>
  );
}
