import { notYet, type Calibration } from '../api/evaluation.ts';
import { format } from '../components/formatNumber.ts';
import { ReliabilityChart } from '../components/ReliabilityChart.tsx';
import { Term } from '../components/Term.tsx';
import styles from './Agents.module.css';

/** The forecast's calibration (AG5): its reliability diagram and Brier, or what it still needs. */
export function CalibrationCard({ title, c }: { title: string; c: Calibration }) {
  const missing = notYet(c.enough, 'independent outcomes');
  return (
    <div className={styles.costs}>
      <h3>{title}</h3>
      {missing !== null || c.brier == null || c.brier_base == null ? (
        <p>{missing ?? 'Not enough yet'}</p>
      ) : (
        <>
          <p data-digits>
            <Term>Brier</Term> {format(c.brier, 'stat')} against {format(c.brier_base, 'stat')} for
            always the base rate ({String(c.n)} forecasts; a bin under 10 is not drawn)
          </p>
          <ReliabilityChart
            calibration={{
              n: c.n,
              forecast: c.forecast,
              observed: c.observed,
              count: c.count,
              brier: c.brier,
              brierBase: c.brier_base,
            }}
          />
        </>
      )}
    </div>
  );
}
