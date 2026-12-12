import type { UseQueryResult } from '@tanstack/react-query';

import { errorText } from '../api/client.ts';
import { useAccountFactors, useEquityFactors, type FactorExposure } from '../api/relations.ts';
import { datesIn } from './calendar.ts';
import { format } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';
import styles from './FactorExposureCard.module.css';

/** |t| at or above this reads as significant (``app.analysis.factors.SIGNIFICANT``). */
const SIGNIFICANT = 2;

/**
 * Factor exposure (QB5, ADR 0149): a series' daily returns regressed on SPY and on each long-only
 * factor ETF less SPY, with Newey-West t-statistics, each factor's part of the mean return a
 * year, and the result in a sentence. Long-only tilts, not the academic factors (the note says so).
 */
export function FactorExposureCard({
  query,
  title = 'Factor exposure',
}: {
  query: UseQueryResult<FactorExposure>;
  title?: string;
}) {
  const f = query.data;
  return (
    <section className={styles.card} aria-label={title}>
      <h3 className={styles.title}>
        {title} <LearnLink target="factor-exposure">how it is computed</LearnLink>
      </h3>
      {query.isError ? (
        <p className={styles.error} role="alert">
          {errorText(query.error)}
        </p>
      ) : f === undefined ? (
        <p className={styles.note}>Reading the factor ETFs…</p>
      ) : (
        <>
          <p className={styles.sentence}>{f.sentence}</p>
          {f.rows.length > 0 && (
            <>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th scope="col">Factor</th>
                    <th scope="col">On</th>
                    <th scope="col">Beta</th>
                    <th scope="col">t (Newey-West)</th>
                    <th scope="col">A year</th>
                  </tr>
                </thead>
                <tbody>
                  {f.rows.map((r) => (
                    <tr
                      key={r.factor}
                      data-significant={(r.t !== null && Math.abs(r.t) >= SIGNIFICANT) || undefined}
                    >
                      <th scope="row">{r.label}</th>
                      <td>{r.series}</td>
                      <td>{r.factor === 'alpha' ? '—' : format(r.coef, 'ratio')}</td>
                      <td>{format(r.t, 'ratio', { signed: true })}</td>
                      <td>{format(r.contribution, 'fraction', { signed: true })}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className={styles.note}>
                {`${format(f.days, 'count')} daily returns`}
                {f.start !== null && f.end !== null && datesIn(`, ${f.start} to ${f.end}`)}
                {`; R² ${format(f.r2, 'stat')}; Newey-West lag ${format(f.lags, 'count')}; the mean return ${format(f.mean, 'fraction', { signed: true })} a year. Bold: |t| ≥ 2.`}
              </p>
            </>
          )}
          <p className={styles.note} role="note">
            {f.note}
          </p>
        </>
      )}
    </section>
  );
}

/** A backtest's equity (its last value each day): the strategy's factor exposure. */
export function EquityFactors({
  days,
  equity,
}: {
  days: readonly number[];
  equity: readonly number[];
}) {
  return <FactorExposureCard query={useEquityFactors(days, equity)} />;
}

/** A paper account's factor exposure (its equity in dollars). */
export function AccountFactors({ account }: { account: string }) {
  return <FactorExposureCard query={useAccountFactors(account)} />;
}
