import type { ReactNode } from 'react';

import styles from './Today.module.css';

/** A row that goes where its item lives (Today's, a day's); `symbol`: its right-click opens that
 *  symbol's menu; `more`: what stands under it. */
export function Row({
  go,
  title,
  symbol,
  more,
  children,
}: {
  go: () => void;
  title: string;
  symbol?: string;
  more?: ReactNode;
  children: ReactNode;
}) {
  return (
    <li>
      <button
        type="button"
        className={styles.row}
        data-symbol-menu={symbol}
        title={title}
        onClick={go}
      >
        {children}
      </button>
      {more}
    </li>
  );
}
