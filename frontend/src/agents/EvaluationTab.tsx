import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { notYet, useEvaluation, type Band, type Calibration } from '../api/evaluation.ts';
import { ReliabilityChart } from '../components/ReliabilityChart.tsx';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { RollingSharpe } from './RollingSharpe.tsx';
import { signedPercent } from './ticketText.ts';

const MONTH = 21; // sessions

function bandText(band: Band, sessions: number): string {
  if (band.status === 'computing')
    return 'Its models’ records are being walked again, once, in the background: the band follows in a minute or two.';
  if (band.status !== 'ready') return `No band: ${band.note ?? 'its models have no record'}.`;
  const after = `after ${String(sessions)} final session${sessions === 1 ? '' : 's'}`;
  switch (band.state) {
    case 'below':
      return `Below the band ${after}: under the lower line, which 95 % of the records its models make never cross. Its edge may be gone.`;
    case 'above':
      return `Above the band ${after}: better than 95 % of its models’ records. Luck counts too.`;
    case 'inside':
      return `Inside the band ${after}: as its models’ records would be.`;
    default:
      return 'No final session yet: the band starts at its first close.';
  }
}

const fixed = (v: number | null | undefined, d = 2) => (v == null ? '—' : v.toFixed(d));
const share = (v: number | null | undefined) => (v == null ? '—' : `${(100 * v).toFixed(0)} %`);

function CalibrationCard({ title, c }: { title: string; c: Calibration }) {
  const missing = notYet(c.enough, 'independent outcomes');
  return (
    <div className={styles.costs}>
      <h3>{title}</h3>
      {missing !== null || c.brier == null || c.brier_base == null ? (
        <p>{missing ?? 'Not enough yet'}</p>
      ) : (
        <>
          <p>
            Brier {c.brier.toFixed(3)} against {c.brier_base.toFixed(3)} for always the base rate (
            {String(c.n)} forecasts; a bin under 10 is not drawn)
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

/**
 * The Evaluation tab (AG5, ADR 0095): a forward record (a live account's or a forward paper
 * agent's) against its models' records. The band and where the record is in it; each statistic
 * with what it needs ("not enough yet" below it); the rolling Sharpe against the out-of-sample
 * one; the forecast's calibration since the start and before it; the practice sessions on its
 * symbols; another forward record over the sessions both have. Nothing here writes.
 */
export function EvaluationTab({ id }: { id: string }) {
  const [compare, setCompare] = useState<string | null>(null);
  const q = useEvaluation(id, compare);
  if (q.isError)
    return (
      <p className={research.error} role="alert">
        {errorText(q.error)}
      </p>
    );
  const e = q.data;
  if (e === undefined)
    return (
      <p className={research.note} role="status">
        Reading its evaluation…
      </p>
    );
  const { forward, excess, track, trades, practice: p, compare: c } = e;
  const needs = (x: { have: number; need: number; ok: boolean }, what: string) =>
    notYet(x, what) ?? `${String(x.have)} ${what}`;
  return (
    <div className={styles.reconciliation}>
      <p className={research.note} role="status">
        {bandText(e.band, e.sessions)}
        {e.band.status === 'ready' &&
          ` Drawn from ${String(e.band.returns)} daily returns of its models (out of sample and holdout), in blocks of a month.`}
        {e.band.status === 'ready' && !e.band.exact && ` ${e.band.note ?? ''}.`}
      </p>
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col">Statistic</th>
            <th scope="col">Value</th>
            <th scope="col">From</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Forward Sharpe, a year</th>
            <td>
              {forward.enough.ok
                ? `${fixed(forward.annual)}; Deflated Sharpe ${fixed(forward.psr)} (one trial)`
                : '—'}
            </td>
            <td>{needs(forward.enough, 'daily returns')}</td>
          </tr>
          <tr>
            <th scope="row">Against buy-and-hold</th>
            <td>
              {excess.enough.ok
                ? `Sharpe ${fixed(excess.annual)} on the excess; Deflated Sharpe ${fixed(excess.psr)}`
                : '—'}
            </td>
            <td>{needs(excess.enough, 'daily returns')}</td>
          </tr>
          <tr>
            <th scope="row">Track record</th>
            <td>
              {track.out_of_sample == null
                ? '—'
                : `Its models’ Sharpe ${track.out_of_sample.toFixed(2)} a year out of sample ${
                    track.needed == null
                      ? 'is too low for any length to tell it from luck'
                      : `needs ${(track.needed / MONTH).toFixed(1)} months: about ${fixed(track.months_left, 1)} more`
                  }${track.own != null ? `; its own record needs ${(track.own / MONTH).toFixed(1)} months` : ''}`}
            </td>
            <td>{`${String(e.sessions)} sessions`}</td>
          </tr>
          <tr>
            <th scope="row">Closed trades</th>
            <td>
              {trades.enough.ok
                ? `${share(trades.hit_rate)} won; on average ${signedPercent(trades.average_win)} and ${signedPercent(trades.average_loss)}`
                : '—'}
            </td>
            <td>{needs(trades.enough, 'trades')}</td>
          </tr>
        </tbody>
      </table>
      <div className={styles.costs}>
        <h3>Rolling Sharpe, 63 sessions</h3>
        {e.rolling.length > 0 ? (
          <RollingSharpe values={e.rolling} reference={track.out_of_sample ?? null} />
        ) : (
          <p>{`Not enough yet (${String(e.sessions)} of 63 sessions)`}</p>
        )}
      </div>
      <CalibrationCard title="Forecast calibration since its start" c={e.calibration} />
      <CalibrationCard title="Forecast calibration before its start" c={e.history} />
      <div className={styles.costs}>
        <h3>You and the model</h3>
        {p.enough.ok ? (
          <p>
            In {String(p.enough.have)} practice sessions on its symbols you beat buy-and-hold{' '}
            {String(p.beat_hold)} times (sign test p = {fixed(p.p_value, 3)}) and the strategy{' '}
            {String(p.beat_strategy)} times; median annual excess {signedPercent(p.median_excess)}
            {p.forward_excess != null &&
              `, the model’s forward excess ${signedPercent(p.forward_excess)}`}
            .
          </p>
        ) : (
          <p>{notYet(p.enough, 'practice sessions on its symbols at its interval')}</p>
        )}
      </div>
      <div className={styles.costs}>
        <h3>
          <label>
            Compare with{' '}
            <select
              value={compare ?? ''}
              onChange={(event) => {
                setCompare(event.target.value === '' ? null : event.target.value);
              }}
            >
              <option value="">None</option>
              {e.candidates.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          </label>
        </h3>
        {e.candidates.length === 0 && <p>No other forward record yet.</p>}
        {c != null &&
          (c.enough.ok ? (
            <p>
              Over {String(c.enough.have)} common sessions: {signedPercent(c.mine)} against{' '}
              {signedPercent(c.theirs)}; Sharpe {fixed(c.mine_sharpe)} against{' '}
              {fixed(c.theirs_sharpe)}; the chance this one is better: {share(c.psr)}.
            </p>
          ) : (
            <p>{notYet(c.enough, 'common sessions')}</p>
          ))}
      </div>
    </div>
  );
}
