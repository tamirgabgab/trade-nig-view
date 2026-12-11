import type { Odds, OddsRange } from '../api/odds.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import styles from './ForecastPanel.module.css';
import { format, formatPrice } from './formatNumber.ts';
import { pct2 as pct } from './formatStats.ts';
import { LearnLink } from './LearnLink.tsx';
import { oddsVerdict } from './oddsView.ts';
import { OddsWhy } from './OddsWhy.tsx';
import { ReliabilityChart } from './ReliabilityChart.tsx';
import { VerdictCard } from './VerdictCard.tsx';

const STATUS: Record<Odds['sources'][number]['status'], string> = {
  kept: 'Kept',
  zero: 'Weight 0: adds nothing',
  left_out: 'Left out',
};
const CENTRES: Record<OddsRange['centre'], string> = {
  forecast: 'Forecast (F1)',
  zero: 'Zero',
};
const METHODS: Record<OddsRange['method'], string> = {
  split: 'Split',
  normalised: 'Normalised by volatility',
};

const stat = (x: number | null) => format(x, 'stat');

/** The Odds tab's result (DT11, ADR 0130): the verdict, the Brier scores against the constant
 *  with the reliability diagram, the sources now and the conformal ranges; DT12's card of why
 *  (ADR 0132) under the verdict; QB3 (ADR 0147): each source's p against the constant and its
 *  q-value among the sources, in words. */
export function OddsResult({ odds, stale }: { odds: Odds; stale: boolean }) {
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const reliability = {
    n: odds.scored,
    brier: odds.brier ?? Number.NaN,
    brierBase: odds.brier_constant ?? Number.NaN,
    forecast: odds.reliability.map((b) => b.forecast),
    observed: odds.reliability.map((b) => b.observed),
    count: odds.reliability.map((b) => b.count),
  };
  return (
    <>
      {stale && (
        <p className={`${styles.note} ${styles.section}`} role="status">
          The drawing or the fields changed since this Run: Run again to see them.
        </p>
      )}
      <VerdictCard title="Odds" verdict={oddsVerdict(odds)} />
      {odds.explain !== null && <OddsWhy e={odds.explain} decimals={decimals} />}
      <section className={styles.section} aria-label="Out of sample">
        <h3 className={styles.heading}>
          Out of sample: Brier, lower is better ({format(odds.scored, 'count')} bars scored)
        </h3>
        <table className={styles.table} aria-label="Odds Brier scores">
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col">Brier</th>
              <th scope="col">Constant, same bars</th>
              <th scope="col">Skill</th>
              <th scope="col">Bars</th>
              <th scope="col" title="Diebold-Mariano: its Brier no better than the constant's">
                p
              </th>
              <th scope="col" title="The q-value among the sources (Settings › Quant's FDR)">
                Among the sources
              </th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Combined</th>
              <td data-digits>{stat(odds.brier)}</td>
              <td data-digits>{stat(odds.brier_constant)}</td>
              <td data-digits>{stat(odds.skill)}</td>
              <td>{format(odds.scored, 'count')}</td>
              <td>—</td>
              <td>—</td>
            </tr>
            {odds.sources.map((s) => (
              <tr key={s.id}>
                <th scope="row">{s.name} alone</th>
                <td data-digits>{stat(s.brier)}</td>
                <td data-digits>{stat(s.brier_constant)}</td>
                <td data-digits>{stat(s.skill)}</td>
                <td>{format(s.n, 'count')}</td>
                <td data-digits>{stat(s.p_value ?? null)}</td>
                <td data-digits>
                  {s.survives === null || s.survives === undefined
                    ? 'Not tested'
                    : `${s.survives ? 'Beats the constant' : 'Not shown better'} (q ${stat(s.q_value ?? null)})`}
                </td>
              </tr>
            ))}
            <tr>
              <th scope="row">Constant (the base rate)</th>
              <td data-digits>{stat(odds.brier_constant)}</td>
              <td>—</td>
              <td>—</td>
              <td>{format(odds.scored, 'count')}</td>
              <td>—</td>
              <td>—</td>
            </tr>
          </tbody>
        </table>
        {odds.scored > 0 && (
          <div className={styles.calibration}>
            <ReliabilityChart calibration={reliability} />
          </div>
        )}
      </section>
      <section className={styles.section} aria-label="Sources">
        <h3 className={styles.heading}>The sources now</h3>
        <table className={styles.table} aria-label="Odds sources">
          <thead>
            <tr>
              <th scope="col">Source</th>
              <th scope="col">Now</th>
              <th scope="col">Weights</th>
              <th scope="col">Kept in refits</th>
            </tr>
          </thead>
          <tbody>
            {odds.sources.map((s) => (
              <tr key={s.id}>
                <th scope="row">{s.name}</th>
                <td>
                  {STATUS[s.status]}
                  {s.why !== null && `: ${s.why}`}
                </td>
                <td>
                  {s.weights.length === 0
                    ? '—'
                    : s.weights.map((w) => format(w, 'ratio')).join(', ')}
                </td>
                <td>{pct(s.kept_share)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className={styles.section} aria-label="Ranges">
        <h3 className={styles.heading}>
          The move over {format(odds.h, 'count')} bars: conformal ranges
        </h3>
        <table className={styles.table} aria-label="Odds ranges">
          <thead>
            <tr>
              <th scope="col">Centre</th>
              <th scope="col">Method</th>
              <th scope="col">Stated</th>
              <th scope="col">Measured</th>
              <th scope="col">Range now</th>
              <th scope="col">Prices</th>
            </tr>
          </thead>
          <tbody>
            {odds.ranges.map((r) => (
              <tr key={`${r.centre}-${r.method}-${String(r.coverage)}`}>
                <th scope="row">{CENTRES[r.centre]}</th>
                <td>{METHODS[r.method]}</td>
                <td>{pct(r.coverage)}</td>
                <td>
                  {r.measured === null
                    ? 'not tested yet'
                    : `${pct(r.measured)} of ${format(r.tested, 'count')}`}
                </td>
                {r.low === null || r.high === null ? (
                  <td colSpan={2}>{r.why}</td>
                ) : (
                  <>
                    <td>
                      {format(r.low_pct, 'percent')} to {format(r.high_pct, 'percent')}
                    </td>
                    <td>
                      {formatPrice(r.low, decimals)} to {formatPrice(r.high, decimals)}
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <p className={`${styles.note} ${styles.section}`}>
        {format(odds.labelled, 'count')} bars labelled, {format(odds.neither, 'count')} hit neither
        level and are left out; {format(odds.fitted, 'count')} of {format(odds.refits, 'count')}{' '}
        refits had enough events. A range holds its coverage on average when the past moves are
        exchangeable with the next one, not on every day (
        <LearnLink target="odds">how it is measured</LearnLink>). A probability is information, not
        a recommendation.
      </p>
    </>
  );
}
