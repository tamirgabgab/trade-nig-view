import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { notYet, useEvaluation, type Band } from '../api/evaluation.ts';
import { format } from '../components/formatNumber.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { CalibrationCard } from './CalibrationCard.tsx';
import { RollingSharpe } from './RollingSharpe.tsx';
import { signedPercent } from './ticketText.ts';

const MONTH = 21; // sessions

/** `need`: the sessions a record is judged from (ADR 0265). */
function bandText(band: Band, sessions: number, need: number): string {
  if (band.status === 'computing')
    return 'Its models’ records are being walked again, once, in the background: the band follows in a minute or two.';
  if (band.status !== 'ready') return `No band: ${band.note ?? 'its models have no record'}.`;
  const after = `after ${String(sessions)} final session${sessions === 1 ? '' : 's'}`;
  switch (band.state) {
    case 'below':
      return `Below the band ${after}: under the lower line, which 95% of its models’ records never cross. Its edge may be gone.`;
    case 'above':
      return `Above the band ${after}: better than 95% of its models’ records. Luck counts too.`;
    case 'inside':
      return `Inside the band ${after}: as its models’ records would be.`;
    default:
      return sessions === 0
        ? 'No final session yet: the band starts at its first close.'
        : `Not judged yet: ${String(sessions)} of ${String(need)} final sessions. Before that a weak record says little.`;
  }
}

/**
 * The Evaluation tab (AG5, ADR 0095): a forward record (a live account's or a forward paper
 * agent's) against its models' records. The band and where the record is in it; each statistic
 * with what it needs ("not enough yet" below it); the rolling Sharpe against the out-of-sample
 * one; the forecast's calibration since the start and before it; the practice sessions on its
 * symbols; another forward record over the sessions both have. A trend portfolio (BT4) has no
 * trades, forecasts or practice. Nothing here writes.
 */
export function EvaluationTab({ id, trend = false }: { id: string; trend?: boolean }) {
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
        {bandText(e.band, e.sessions, e.forward.enough.need)}
        {e.band.status === 'ready' &&
          ` Drawn from ${String(e.band.returns)} daily returns of its models (out of sample and holdout), in month-long blocks.`}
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
                ? `${format(forward.annual, 'ratio')}; Deflated Sharpe ${format(forward.psr, 'ratio')} (one trial)`
                : '—'}
            </td>
            <td>{needs(forward.enough, 'daily returns')}</td>
          </tr>
          <tr>
            <th scope="row">Against buy-and-hold</th>
            <td>
              {excess.enough.ok
                ? `Sharpe ${format(excess.annual, 'ratio')} on the excess; Deflated Sharpe ${format(excess.psr, 'ratio')}`
                : '—'}
            </td>
            <td>{needs(excess.enough, 'daily returns')}</td>
          </tr>
          <tr>
            <th scope="row">Track record</th>
            <td>
              {track.out_of_sample == null
                ? '—'
                : `Its models’ Sharpe ${format(track.out_of_sample, 'ratio')} a year out of sample ${
                    track.needed == null
                      ? 'is too low for any length to tell it from luck'
                      : `needs ${format(track.needed / MONTH, 'number')} months: about ${format(track.months_left, 'number')} more`
                  }${track.own != null ? `; its own record needs ${format(track.own / MONTH, 'number')} months` : ''}`}
            </td>
            <td>{`${String(e.sessions)} sessions`}</td>
          </tr>
          {!trend && (
            <tr>
              <th scope="row">Closed trades</th>
              <td>
                {trades.enough.ok
                  ? `${format(trades.hit_rate, 'fraction')} won; on average ${signedPercent(trades.average_win)} and ${signedPercent(trades.average_loss)}`
                  : '—'}
              </td>
              <td>{needs(trades.enough, 'trades')}</td>
            </tr>
          )}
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
      {!trend && (
        <>
          <CalibrationCard title="Forecast calibration since its start" c={e.calibration} />
          <CalibrationCard title="Forecast calibration before its start" c={e.history} />
          <div className={styles.costs}>
            <h3>You and the model</h3>
            {p.enough.ok ? (
              <p>
                In {String(p.enough.have)} practice sessions on its symbols you beat buy-and-hold{' '}
                {String(p.beat_hold)} times (sign test p ={' '}
                <span data-digits>{format(p.p_value, 'stat')}</span>) and the strategy{' '}
                {String(p.beat_strategy)} times; median annual excess{' '}
                {signedPercent(p.median_excess)}
                {p.forward_excess != null &&
                  `, the model’s forward excess ${signedPercent(p.forward_excess)}`}
                .
              </p>
            ) : (
              <p>{notYet(p.enough, 'practice sessions on its symbols at its interval')}</p>
            )}
          </div>
        </>
      )}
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
          (c.note != null ? (
            <p>{`Not compared: ${c.note}`}</p>
          ) : c.enough.ok ? (
            <p>
              Over {String(c.enough.have)} common sessions: {signedPercent(c.mine)} against{' '}
              {signedPercent(c.theirs)}; Sharpe {format(c.mine_sharpe, 'ratio')} against{' '}
              {format(c.theirs_sharpe, 'ratio')}; the chance this one is better:{' '}
              {format(c.psr, 'fraction')}.
            </p>
          ) : (
            <p>{notYet(c.enough, 'common sessions')}</p>
          ))}
      </div>
    </div>
  );
}
