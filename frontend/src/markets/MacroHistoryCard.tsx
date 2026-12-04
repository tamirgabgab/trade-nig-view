import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useMacroHistory } from '../api/markets.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import research from '../research/Research.module.css';
import { MacroChart } from './MacroChart.tsx';
import styles from './Markets.module.css';

/** The ranges, in years (null: from 1994, before which Israel's inflation was another world). */
const RANGES: [string, number | null][] = [
  ['1 year', 1],
  ['5 years', 5],
  ['10 years', 10],
  ['Since 1994', null],
];

const today = () => new Date().toISOString().slice(0, 10);

/**
 * Israel over time (M2, ADR 0093): the Bank of Israel rate, the real rate on the CPI known that
 * day, inflation, the monthly CPI, USD/ILS and the new mortgages' rates, each on a small chart
 * over one range. A series that cannot be had leaves the others.
 */
export function MacroHistoryCard() {
  const [years, setYears] = useState<number | null>(10);
  const query = useMacroHistory(years);
  // The range's first day: the step series start on it (the rate in effect then).
  const start = (query.data ?? [])
    .map((s) => s.points[0]?.date)
    .filter((d): d is string => d !== undefined)
    .reduce((a, b) => (b < a ? b : a), today());
  return (
    <section
      className={[styles.card, styles.history].join(' ')}
      aria-labelledby="markets-israel-history"
    >
      <div className={styles.cardHead}>
        <h2 id="markets-israel-history" className={styles.title}>
          Israel over time
        </h2>
        <label className={research.field}>
          Range
          <select
            value={years === null ? 'all' : String(years)}
            onChange={(event) => {
              setYears(event.target.value === 'all' ? null : Number(event.target.value));
            }}
          >
            {RANGES.map(([label, value]) => (
              <option key={label} value={value === null ? 'all' : String(value)}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {query.isError && (
        <p className={styles.meta} role="alert">
          {errorText(query.error)}
        </p>
      )}
      {query.data === undefined && !query.isError && (
        <p className={styles.meta} role="status">
          Loading the Bank of Israel&apos;s history…
        </p>
      )}
      {query.data !== undefined && (
        <div className={styles.macroGrid}>
          {query.data.map((series) =>
            series.points.length === 0 ? (
              <div key={series.id} className={styles.macroChart}>
                <span className={styles.macroName}>{series.name}</span>
                <p className={styles.meta}>Not available: {series.error ?? 'no values'}</p>
              </div>
            ) : (
              <MacroChart key={series.id} series={series} start={start} end={today()} />
            ),
          )}
        </div>
      )}
      {query.data !== undefined && (
        <p className={styles.meta}>
          The real rate uses only the CPI published by each day; the CPI charts are dated by the
          month they describe:{' '}
          <LearnLink target="real-rate">The real rate, and what was known when</LearnLink>.
        </p>
      )}
    </section>
  );
}
