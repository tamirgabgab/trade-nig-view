import { errorText } from '../api/client.ts';
import { type AgentSample, type Proposal, useDecide } from '../api/researchAgent.ts';
import { Button } from '../components/Button.tsx';
import { format, plural } from '../components/formatNumber.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { dayOf } from './format.ts';
import styles from './Research.module.css';

const pct = (x: number | null | undefined) => format(x, 'fraction', { signed: true });
const rate = (x: number | null | undefined) => format(x, 'fraction');
const stat = (x: number | null | undefined) => format(x, 'stat');
const count = (n: number) => format(n, 'count');
const range = (b: AgentSample['mean_ci'], show = pct) =>
  b == null ? '' : ` (${show(b.low)} to ${show(b.high)})`;

const STATE: Record<Proposal['state'], string> = {
  proposed: 'Proposed',
  approved: 'Approved: watched',
  dismissed: 'Dismissed (still counted)',
};

/** One proposal (NT7): the rule in words and as an expression, its discovery and holdout numbers
 *  side by side, what NT4's follow-up would have shown, the count it was chosen from and why it
 *  may be luck; Approve makes the watcher, Dismiss keeps it in the log. */
export function ProposalCard({ p }: { p: Proposal }) {
  const zone = useDisplayTimeZone();
  const decide = useDecide();
  const showToast = useUiStore((s) => s.showToast);
  const ev = p.evidence;
  const [d, h] = [ev.discovery, ev.holdout];
  const f = ev.follow_up;
  const rows: [string, string, string][] = [
    [
      'Occurrences',
      `${count(d.n)} on ${plural(d.dates, 'date')}`,
      `${count(h.n)} on ${plural(h.dates, 'date')}`,
    ],
    ['Mean net', pct(d.mean_net), `${pct(h.mean_net)}${range(h.mean_ci)}`],
    ['Median net', pct(d.median_net), pct(h.median_net)],
    [
      'Hit rate',
      `${rate(d.hit_rate)}${range(d.hit_ci, rate)}`,
      `${rate(h.hit_rate)}${range(h.hit_ci, rate)}`,
    ],
    ['Edge over the baseline', pct(d.edge), `${pct(h.edge)}${range(h.edge_ci)}`],
    ['t', stat(d.t), stat(h.t)],
  ];
  const go = (state: 'approved' | 'dismissed') => {
    decide.mutate(
      { id: p.id, state },
      {
        onSuccess: () => {
          showToast(
            state === 'approved'
              ? `Created watcher: Agent: ${p.title}, with a ${plural(p.horizon, 'bar')} follow-up`
              : `Dismissed: ${p.title}`,
          );
        },
      },
    );
  };
  return (
    <article className={styles.proposal} aria-label={`Proposal: ${p.title}`}>
      <h4 className={styles.subhead}>{p.title}</h4>
      <p className={styles.note}>
        <code>{p.expression}</code>
        {` · ${p.side === 'long' ? 'Long' : 'Short'}, ${plural(p.horizon, 'bar')} · ${STATE[p.state]}`}
      </p>
      {p.flagged && (
        <p className={styles.warning} role="note">
          Flagged for review: the watcher&apos;s live record fell out of the holdout&apos;s interval
          of the mean net (the edge may have decayed).
        </p>
      )}
      <div className={styles.matrixFrame}>
        <table className={styles.table} aria-label="Discovery and holdout">
          <thead>
            <tr>
              <th scope="col" />
              <th scope="col">Discovery (the search)</th>
              <th scope="col">{`Holdout (from ${dayOf(p.holdout_from, zone)})`}</th>
            </tr>
          </thead>
          <tbody data-digits>
            {rows.map(([name, a, b]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{a}</td>
                <td>{b}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className={styles.facts} aria-label="The tests">
        <dt>Holdout tests</dt>
        <dd data-digits>
          {`p ${stat(h.p)}, q ${stat(ev.q)} (BH over ${plural(p.family.holdout_family, 'candidate')}), StepM ${ev.stepm ? 'keeps it' : 'does not keep it'}, SPA p ${stat(ev.spa_p)}, Deflated Sharpe ${stat(ev.dsr)}`}
        </dd>
        <dt>Double costs</dt>
        <dd>{`Mean net ${pct(ev.double_cost_net)} with every cost twice`}</dd>
        <dt>Stability</dt>
        <dd>
          {`${count(ev.folds_positive)} of ${count(ev.folds)} purged discovery folds positive; ${rate(ev.symbols_positive)} of ${plural(ev.symbols, 'symbol')} with a positive holdout edge`}
          {ev.years.length > 0 &&
            `; by year: ${ev.years.map((y) => `${y.label} ${pct(y.mean_net)}`).join(', ')}`}
          {ev.regimes.length > 0 &&
            `; by regime: ${ev.regimes.map((r) => `${r.label} ${pct(r.mean_net)}`).join(', ')}`}
        </dd>
        <dt>The follow-up</dt>
        <dd>
          {`NT4 on the holdout: ${plural(f.trades, 'trade')}, ${count(f.wins)} won, mean ${pct(f.mean_net)}, best ${pct(f.best)}, worst ${pct(f.worst)}, sum ${pct(f.total)}`}
        </dd>
        <dt>Chosen from</dt>
        <dd>
          {`${plural(p.family.candidates, 'candidate')} in its run, ${count(p.family.tried)} ever tried on this set, side and horizon; ${plural(p.family.holdout_runs, 'run')} looked at this holdout`}
        </dd>
      </dl>
      <h5 className={styles.subhead}>Why this may be luck</h5>
      <ul className={styles.note}>
        {p.luck.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {p.state === 'proposed' && (
        <div className={styles.bar}>
          <Button
            variant="primary"
            onClick={() => {
              go('approved');
            }}
            disabled={decide.isPending}
          >
            Approve
          </Button>
          <Button
            onClick={() => {
              go('dismissed');
            }}
            disabled={decide.isPending}
          >
            Dismiss
          </Button>
        </div>
      )}
      {decide.isError && (
        <p className={styles.error} role="alert">
          {errorText(decide.error)}
        </p>
      )}
    </article>
  );
}
