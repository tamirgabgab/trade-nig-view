import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo } from 'react';

import { errorText } from '../api/client.ts';
import { notYet } from '../api/evaluation.ts';
import { MODELS, useBoardFilter, type FilterRefit, type MetaFilter } from '../api/metaFilter.ts';
import type { ProfileId } from '../api/strategies.ts';
import { formatDay } from '../components/calendar.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { symbolName } from '../components/symbolName.ts';
import { Term } from '../components/Term.tsx';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { CalibrationCard } from './CalibrationCard.tsx';
import { FeatureCurve } from './FeatureCurve.tsx';
import { signedPercent } from './ticketText.ts';

type Side = MetaFilter['filtered_stats'];

const CAPITAL = 100; // the curves' start: a growth of 100
const day = (d: number) => new Date(d * 86_400_000).toISOString().slice(0, 10);

function growth(returns: readonly number[]): number[] {
  let e = CAPITAL;
  return returns.map((r) => (e *= 1 + r));
}

interface Statistic {
  name: string;
  enough: (s: Side) => Parameters<typeof notYet>[0];
  what: string;
  text: (s: Side, trials: number) => string;
}
const DAYS = { enough: (s: Side) => s.sharpe.enough, what: 'daily returns' };
const TRADES = { enough: (s: Side) => s.trades.enough, what: 'trades' };
const STATISTICS: readonly Statistic[] = [
  { ...DAYS, name: 'Sharpe, a year', text: (s) => format(s.sharpe.annual, 'ratio') },
  {
    ...DAYS,
    name: 'Deflated Sharpe',
    text: (s, trials) =>
      s.deflated == null ? '—' : `${format(s.deflated, 'ratio')} over ${String(trials)} trials`,
  },
  { ...TRADES, name: 'Hit rate', text: (s) => format(s.trades.hit_rate, 'fraction') },
  {
    ...TRADES,
    name: 'Average win and loss',
    text: (s) =>
      `${signedPercent(s.trades.average_win)} and ${signedPercent(s.trades.average_loss)}`,
  },
];

/** The record without and with the filter: the statistics one side at least can show, and one line
 *  on the others (BT5). */
function Sides({ f }: { f: MetaFilter }) {
  const sides = [f.unfiltered_stats, f.filtered_stats];
  const shown = STATISTICS.filter((x) => sides.some((s) => x.enough(s).ok));
  const missing = new Map<string, string[]>(); // what they need: the statistics that need it
  for (const x of STATISTICS) {
    const need = shown.includes(x) ? null : notYet(x.enough(f.filtered_stats), x.what);
    if (need !== null) missing.set(need, [...(missing.get(need) ?? []), x.name]);
  }
  const trades = `${String(f.taken)} taken, ${String(f.blocked)} passed on`;
  return (
    <>
      {shown.length > 0 ? (
        <table className={styles.table} aria-label="With and without the filter">
          <thead>
            <tr>
              <th scope="col">Statistic</th>
              <th scope="col">Without</th>
              <th scope="col">With the filter</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((x) => (
              <tr key={x.name}>
                <th scope="row">
                  <Term>{x.name}</Term>
                </th>
                {sides.map((s, i) => (
                  <td key={i}>{notYet(x.enough(s), x.what) ?? x.text(s, f.trials)}</td>
                ))}
              </tr>
            ))}
            <tr>
              <th scope="row">Trades</th>
              <td>{String(f.total)}</td>
              <td>{trades}</td>
            </tr>
          </tbody>
        </table>
      ) : (
        <p>
          {String(f.total)} trades: {trades}.
        </p>
      )}
      {[...missing].map(([need, names]) => (
        <p key={need} className={styles.muted}>
          {names.join(', ')}: {need.replace('Not', 'not')}.
        </p>
      ))}
    </>
  );
}

/** The windows a filter was fitted in, and one line on those where none was (BT5). */
function Refits({ f }: { f: MetaFilter }) {
  const all = [...f.refits, f.current];
  const fitted = all.filter((r) => r.choice !== 'none');
  const none = all.filter((r) => r.choice === 'none');
  const last = none.at(-1);
  return (
    <>
      {fitted.length > 0 && (
        <table className={styles.table} aria-label="Refits">
          <thead>
            <tr>
              <th scope="col">Window from</th>
              <th scope="col">Model</th>
              <th scope="col">Fitted on</th>
              <th scope="col">Left out</th>
              <th scope="col">Its trades</th>
            </tr>
          </thead>
          <tbody>
            {fitted.map((r) => (
              <tr key={r.first ?? 'now'}>
                <th scope="row">
                  {r.first != null ? formatDay(r.first) : 'Now (the recommendations’)'}
                </th>
                <td>{modelText(r)}</td>
                <td>
                  {String(r.trades)} trades: {String(r.wins)} earned, {String(r.losses)} not
                </td>
                <td>{r.left_out.join(', ') || '—'}</td>
                <td>
                  {r.first === null ? '—' : `${String(r.taken)} of ${String(r.tested)} taken`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {last !== undefined && (
        <p className={styles.muted}>
          No filter in {String(none.length)} of its {String(all.length)} fits;{' '}
          {last.first === null ? 'now' : `the last, from ${formatDay(last.first)}`}:{' '}
          {last.why ?? 'no reason kept'}.
        </p>
      )}
    </>
  );
}

/** Its verdict: the trades it took against 1,000 random filters of the same size. */
function nullText(f: MetaFilter): string {
  const n = f.null;
  const missing = notYet(n.enough, 'trades taken by a fitted filter');
  if (missing !== null) return `${missing}: no verdict.`;
  const against = `${signedPercent(n.mean)} a trade against ${signedPercent(n.random)} for 1,000 random filters of the same size (p = ${format(n.p, 'stat')})`;
  return n.edge === true ? `An edge: ${against}.` : `No edge found: ${against}.`;
}

function modelText(r: FilterRefit): string {
  if (r.choice === 'none') return 'No filter';
  const gam =
    r.choice === 'gam' && r.edf != null ? `, ${format(r.edf, 'number')} effective parameters` : '';
  return `${MODELS[r.choice]} (EPV ${format(r.epv, 'number')}${gam})`;
}

/**
 * The meta-label filter under a board (AG6, ADR 0097): the model's record with and without a
 * second model that passes on the trades it expects not to earn after costs, refitted at each
 * window of the walk on the trades closed before it. Its verdict against random filters, the
 * refits (the rule's every decision), the current model's curves, its calibration and the
 * newest trades. Shown only: the tickets, the board and the agents do not change with it.
 */
export function FilterCard({
  profile,
  model,
  zone,
  waiting,
}: {
  profile: ProfileId;
  model: string | null;
  zone: string;
  /** A ticket's line waits for its walk. */
  waiting: boolean;
}) {
  const q = useBoardFilter(profile, model);
  const status = q.data?.status;
  // Once its walk is done, so are the tickets' lines that wait for it: read the board again.
  const client = useQueryClient();
  useEffect(() => {
    if (waiting && status !== undefined && status !== 'computing')
      void client.invalidateQueries({ queryKey: ['recommendations'] });
  }, [waiting, status, client]);
  const f = q.data?.filter ?? null;
  const curves = useMemo(
    () =>
      f === null
        ? null
        : { time: f.days.map(day), with: growth(f.filtered), without: growth(f.without) },
    [f],
  );
  if (model === null) return null;
  let body;
  if (q.isError)
    body = (
      <p className={research.error} role="alert">
        {errorText(q.error)}
      </p>
    );
  else if (status === undefined) body = <p>Reading the filter…</p>;
  else if (status === 'computing')
    body = (
      <p role="status">
        Its trades are walked once in the background with the filter: a minute or two.
      </p>
    );
  else if (f === null || curves === null) body = <p>No filter: {q.data?.note ?? 'no record'}.</p>;
  else
    body = (
      <>
        <p>
          A second model, refitted at each window of the walk on the trades closed before it (an
          embargo of the profile&apos;s horizon), passes on a trade where P(earn) × average win ≤ (1
          − P(earn)) × average loss. Shown only: the recommendations and agents do not change.
          {!f.exact && ' Walked on the current data, not exactly as its leaderboard run.'}
        </p>
        <p role="status">
          <strong data-digits>{nullText(f)}</strong>
        </p>
        <Sides f={f} />
        <EquityChart
          time={curves.time}
          equity={curves.with}
          held={curves.without}
          split={null}
          capital={CAPITAL}
          height={180}
          zone={zone}
          label="With the filter"
          heldLabel="Without"
        />
        <p className={styles.muted}>
          Out of sample, then the holdout from {formatDay(f.holdout_from)}; a trade passed on is
          flat over its bars. Rule {f.rule}.
        </p>
        <Refits f={f} />
        {f.curves.length > 0 && (
          <div className={styles.curves} aria-label="The recommendations' model">
            {f.curves.map((c) => (
              <FeatureCurve key={c.feature} curve={c} />
            ))}
          </div>
        )}
        <CalibrationCard title="P(earn) against whether the trade earned" c={f.calibration} />
        <details>
          <summary>
            The newest {String(f.trades.length)} of its {String(f.total)} trades
          </summary>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">Day</th>
                <th scope="col">Symbol</th>
                <th scope="col">Side</th>
                <th scope="col">Net</th>
                <th scope="col">P(earn)</th>
                <th scope="col">Filter</th>
              </tr>
            </thead>
            <tbody>
              {[...f.trades].reverse().map((t, i) => (
                <tr key={i}>
                  <th scope="row">{formatDay(t.day)}</th>
                  <td>{symbolName(t.symbol)}</td>
                  <td>{t.side === 1 ? 'Long' : 'Short'}</td>
                  <td>
                    <Gain value={t.ret} text={signedPercent(100 * t.ret)} />
                  </td>
                  <td>{format(t.p, 'fraction')}</td>
                  <td>{t.p === null ? 'No filter' : t.taken ? 'Taken' : 'Passed on'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </>
    );
  return (
    <section className={styles.costs} aria-labelledby="board-filter">
      <h3 id="board-filter">Meta-label filter</h3>
      {body}
    </section>
  );
}
