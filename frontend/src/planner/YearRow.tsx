import { ChevronRight } from 'lucide-react';
import type { ReactNode } from 'react';

import styles from './Planner.module.css';

/** A table's row of a year, which opens to the year's rows (UI1); `children`: its other cells. */
export function YearRow({
  year,
  shown,
  onToggle,
  children,
}: {
  year: string;
  shown: boolean;
  onToggle: () => void;
  children: ReactNode;
}) {
  return (
    <tr className={styles.year}>
      <td>
        <button type="button" aria-expanded={shown} onClick={onToggle}>
          <ChevronRight size={14} aria-hidden />
          {year}
        </button>
      </td>
      {children}
    </tr>
  );
}
