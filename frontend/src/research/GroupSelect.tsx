import type { ReactNode } from 'react';

import { TREND_WINDOW, useSectorReturns } from '../api/sectors.ts';
import styles from './Research.module.css';

/**
 * A choice between the page's default set (`all`, value '') and one of the backend's groups (a
 * sector, the Tel Aviv shares). The names come from the sectors query the Returns tab loads.
 */
export function GroupSelect({
  label,
  all,
  value,
  onChange,
  children,
}: {
  label: string;
  /** The name of the default set, e.g. "The sector ETFs". */
  all: string;
  value: string;
  onChange: (group: string) => void;
  /** More options of one tab, after the groups. */
  children?: ReactNode;
}) {
  const groups = useSectorReturns('total', TREND_WINDOW).data?.groups ?? [];
  return (
    <label className={styles.field}>
      {label}
      <select
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      >
        <option value="">{all}</option>
        {groups.map((g) => (
          <option key={g.name} value={g.name}>
            {g.name}
          </option>
        ))}
        {children}
      </select>
    </label>
  );
}
