import { useContext } from 'react';

import { datesIn, formatDay } from '../components/calendar.ts';
import { plural } from '../components/formatNumber.ts';
import styles from './Portfolio.module.css';
import { SaidAbove } from './saidAbove.ts';

const CARRIED = /: price carried from (\d{4}-\d{2}-\d{2})$/;

/**
 * What the backend warns of, each once, its dates by Settings › Dates & time (QW4). Prices carried
 * from an earlier day come a line a holding: two or more are one line that opens (DH0), already
 * `open` where a decision is made. Every other warning says that a number is off, and stays shown.
 * What the page says above its tabs, word for word, is not said again in one (DP1).
 */
export function Warnings({
  of,
  open = false,
}: {
  of: readonly string[] | undefined;
  open?: boolean;
}) {
  const above = useContext(SaidAbove);
  const all = [...new Set(of)].filter((w) => !above.includes(w));
  const old = all.filter((w) => CARRIED.test(w));
  const fold = old.length > 1;
  const days = new Set(old.map((w) => CARRIED.exec(w)?.[1] ?? ''));
  const [day = ''] = days;
  const line = (w: string) => (
    <p key={w} className={styles.warning}>
      {datesIn(w)}
    </p>
  );
  return (
    <>
      {all.filter((w) => !fold || !CARRIED.test(w)).map(line)}
      {fold && (
        <details open={open}>
          <summary className={styles.fold} data-warn="">
            {plural(old.length, 'price')} carried from{' '}
            {days.size === 1 ? formatDay(day) : 'an earlier day'}
          </summary>
          {old.map(line)}
        </details>
      )}
    </>
  );
}
