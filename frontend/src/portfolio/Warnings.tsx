import { datesIn } from '../components/calendar.ts';
import styles from './Portfolio.module.css';

/** What the backend warns of, each once, its dates by Settings › Dates & time (QW4). */
export function Warnings({ of }: { of: readonly string[] | undefined }) {
  return [...new Set(of)].map((w) => (
    <p key={w} className={styles.warning}>
      {datesIn(w)}
    </p>
  ));
}
