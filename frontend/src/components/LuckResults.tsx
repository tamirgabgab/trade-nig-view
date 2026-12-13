import type { LuckQuery } from '../api/evaluate.ts';
import { errorText } from '../api/client.ts';
import { useLuck, type Resampled } from '../api/evaluate.ts';
import styles from './BacktestPanel.module.css';
import { trialsText } from './evaluationText.ts';
import { FamilyStaleNote } from './FamilyStaleNote.tsx';
import { FamilyVerdict } from './FamilyVerdict.tsx';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';

const ROWS: [keyof Pick<Resampled, 'cagr' | 'total_return' | 'max_drawdown'>, string][] = [
  ['cagr', 'Net annual return'],
  ['total_return', 'Total return'],
  ['max_drawdown', 'Deepest drawdown'],
];

/** One bootstrap's 5%, median and 95% (a function, not a component: one component per file). */
function spread(label: string, r: Resampled | null | undefined, why: string) {
  if (r === null || r === undefined) return <p className={f.note}>{why}</p>;
  return (
    <table className={f.table} aria-label={label}>
      <thead>
        <tr>
          <th scope="col">{label}</th>
          <th scope="col">5%</th>
          <th scope="col">Median</th>
          <th scope="col">95%</th>
        </tr>
      </thead>
      <tbody>
        {ROWS.map(([key, name]) => (
          <tr key={key}>
            <th scope="row">{name}</th>
            <td>{formatFraction(r[key].p5)}</td>
            <td>{formatFraction(r[key].p50)}</td>
            <td>{formatFraction(r[key].p95)}</td>
          </tr>
        ))}
        <tr>
          <th scope="row">Draws that lost money</th>
          <td colSpan={3}>{formatFraction(r.loss_share)}</td>
        </tr>
      </tbody>
    </table>
  );
}

/**
 * Luck against skill for the backtest (B4): its trades and its bar returns redrawn 1,000 times
 * each from seed 0 (Settings › Calculations, DEF6), the chance its true Sharpe is above zero, and the Deflated Sharpe among
 * every configuration of its rules tried on the symbol. QB3 (ADR 0147): its excess over
 * buy-and-hold on the same bars, bootstrapped in blocks, as a family of one.
 */
export function LuckResults({ query }: { query: LuckQuery }) {
  const result = useLuck(query);
  const r = result.data;
  if (result.isFetching && r === undefined) {
    return (
      <p className={f.note} role="status">
        Redrawing the trades and the bars…
      </p>
    );
  }
  if (result.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(result.error)}
      </p>
    );
  }
  if (r === undefined) return null;
  return (
    <>
      <p className={f.note}>
        Probabilistic Sharpe {formatFraction(r.probabilistic_sharpe)}: the chance its true Sharpe is
        above zero, from {r.bars} bars, their skew and fat tails.{' '}
        {trialsText(r.trials, r.deflated_sharpe, r.symbol)} Redrawn{' '}
        {format(r.by_bar?.draws ?? r.by_trade?.draws ?? null, 'count')} times from seed{' '}
        {format(r.seed, 'count')}.
      </p>
      <div className={styles.columns}>
        {spread('The trades redrawn', r.by_trade, 'No trades to redraw.')}
        {spread(
          `The bars redrawn, in blocks of ${String(r.block_bars)}`,
          r.by_bar,
          'Too few bars to redraw.',
        )}
      </div>
      <p className={f.note}>
        Each draw is one other order of the same trades (with replacement), or of the same bars in
        blocks of about a month: the spread a single history hides. Past results, not a forecast.
      </p>
      {r.against_hold !== null && r.against_hold !== undefined && (
        <p className={f.note}>
          Against buy-and-hold on the same bars, its excess redrawn in blocks of{' '}
          {format(r.against_hold.block_bars, 'count')}:{' '}
          <FamilyVerdict row={r.against_hold.rows[0]} />. A candidate to study, not a proven edge.{' '}
          <LearnLink target="multiple-testing">How it works</LearnLink>
        </p>
      )}
      {r.against_hold !== null && r.against_hold !== undefined && (
        <FamilyStaleNote params={r.against_hold.params} />
      )}
    </>
  );
}
