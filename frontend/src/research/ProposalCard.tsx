import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  type AgentSample,
  type Proposal,
  useDecide,
  useTestProposal,
} from '../api/researchAgent.ts';
import { Button } from '../components/Button.tsx';
import { format, plural } from '../components/formatNumber.ts';
import { ReasonDialog } from '../components/ReasonDialog.tsx';
import { showBoard } from '../components/showBoard.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { dayOf, signedPercent as pct } from './format.ts';
import styles from './Research.module.css';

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
 *  may be luck; Approve makes the watcher, Test as a strategy puts its rule on the Position
 *  leaderboard (BT4, also once approved), Dismiss keeps it in the log with the user's reason. */
export function ProposalCard({ p }: { p: Proposal }) {
  const zone = useDisplayTimeZone();
  const decide = useDecide();
  const test = useTestProposal();
  const [dismissing, setDismissing] = useState(false);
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
      {p.reason != null && <p className={styles.note}>Why you dismissed it: {p.reason}</p>}
      {p.state !== 'dismissed' && (
        <>
          <div className={styles.bar}>
            {p.state === 'proposed' && (
              <Button
                variant="primary"
                onClick={() => {
                  decide.mutate(
                    { id: p.id, decision: { state: 'approved' } },
                    {
                      onSuccess: () => {
                        showToast(
                          `Created watcher: Agent: ${p.title}, with a ${plural(p.horizon, 'bar')} follow-up`,
                        );
                      },
                    },
                  );
                }}
                disabled={decide.isPending}
              >
                Approve
              </Button>
            )}
            {p.tested == null ? (
              <Button
                onClick={() => {
                  test.mutate(p.id);
                }}
                disabled={test.isPending}
              >
                Test as a strategy
              </Button>
            ) : (
              <Button
                onClick={() => {
                  showBoard('position');
                }}
              >
                Open the Position leaderboard
              </Button>
            )}
            {p.state === 'proposed' && (
              <Button
                onClick={() => {
                  setDismissing(true);
                }}
                disabled={decide.isPending}
              >
                Dismiss
              </Button>
            )}
          </div>
          <p className={styles.note}>
            {p.tested == null
              ? 'Approve makes an alert. Test as a strategy adds its rule to the Position leaderboard, or do both.'
              : 'Its rule is on the Position leaderboard: Run walks it beside the other families.'}{' '}
            The leaderboard runs it on its own symbols, not on this set, over days the agent had
            already seen: a good row there is not new evidence.
          </p>
        </>
      )}
      {[decide, test].map(
        (m, i) =>
          m.isError && (
            <p key={i} className={styles.error} role="alert">
              {errorText(m.error)}
            </p>
          ),
      )}
      {dismissing && (
        <ReasonDialog
          title="Dismiss the proposal"
          message={`Dismiss “${p.title}”? It stays in the agent's log and is still counted among the tries.`}
          confirmLabel="Dismiss the proposal"
          onSubmit={(reason) =>
            decide.mutateAsync({ id: p.id, decision: { state: 'dismissed', reason } }).then(() => {
              showToast(`Dismissed: ${p.title}`);
            })
          }
          onClose={() => {
            setDismissing(false);
          }}
        />
      )}
    </article>
  );
}
