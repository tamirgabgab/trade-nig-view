import { errorText } from '../api/client.ts';
import { datesIn } from '../components/calendar.ts';
import styles from './Portfolio.module.css';

/** Why a read or a change of the ledger failed, its dates by Settings › Dates & time (QW4); none
 *  (null): nothing. `wide`: the whole row of a dialog's form. */
export function Failed({ error, wide = false }: { error: unknown; wide?: boolean }) {
  if (error === null || error === undefined) return null;
  return (
    <p className={wide ? `${styles.error} ${styles.wide}` : styles.error} role="alert">
      {datesIn(errorText(error))}
    </p>
  );
}
