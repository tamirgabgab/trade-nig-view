import { errorText } from '../api/client.ts';
import { useMacroValues, type MacroValue } from '../api/markets.ts';
import { formatDay } from '../components/calendar.ts';
import { formatSigned } from '../components/formatNumber.ts';
import styles from './Markets.module.css';

/** Decimals by series: the rate as the Bank of Israel sets it, inflation as the CBS publishes it. */
const DECIMALS: Record<string, number> = { boi_rate: 2, inflation: 1, usd_ils_boi: 3 };
const RATE = 'boi_rate';
const MONTHLY = 'inflation';

/** A monthly value is of its month ('MM/YYYY'), a daily one of its day. */
const when = (v: MacroValue, day: string | null) => {
  if (day === null) return '—';
  return v.id === MONTHLY ? formatDay(day).slice(3) : formatDay(day);
};

function amount(v: MacroValue, value: number) {
  const text = value.toFixed(DECIMALS[v.id] ?? 2);
  return v.unit === '%' ? `${text}%` : `${text} ${v.unit}`;
}

/**
 * Israel's macro values (G5-10): the Bank of Israel's rate (since its last decision, against the
 * rate before it), the yearly inflation (the CPI over 12 months, against the month before) and the
 * official dollar rate (against the day before). Each comes on its own: one that cannot be had
 * leaves the others.
 */
export function MacroCard() {
  const query = useMacroValues();
  return (
    <section className={styles.card} aria-labelledby="markets-macro">
      <div className={styles.cardHead}>
        <h2 id="markets-macro" className={styles.title}>
          Israel
        </h2>
      </div>
      {query.isError && (
        <p className={styles.meta} role="alert">
          {errorText(query.error)}
        </p>
      )}
      {query.data === undefined && !query.isError && (
        <p className={styles.meta} role="status">
          Loading the Bank of Israel&apos;s values…
        </p>
      )}
      {query.data !== undefined && (
        <dl className={styles.macro}>
          {query.data.map((v) => {
            const step = v.previous === null || v.value === null ? null : v.value - v.previous;
            const decimals = DECIMALS[v.id] ?? 2;
            return (
              <div key={v.id}>
                <dt>{v.name}</dt>
                {v.value === null ? (
                  <dd className={styles.meta}>Not available: {v.error ?? 'no values yet'}</dd>
                ) : (
                  <dd>
                    <span className={styles.macroValue}>{amount(v, v.value)}</span>{' '}
                    <span className={styles.meta}>
                      {v.id === RATE ? 'since' : 'of'} {when(v, v.time)}
                      {v.stale && ' (the last refresh failed)'}
                    </span>
                    {step !== null && v.previous !== null && (
                      <div className={styles.meta}>
                        {formatSigned(step, decimals)}
                        {v.unit === '%' ? ' pt' : ''} from {amount(v, v.previous)} (
                        {when(v, v.previousTime)})
                      </div>
                    )}
                  </dd>
                )}
              </div>
            );
          })}
        </dl>
      )}
    </section>
  );
}
