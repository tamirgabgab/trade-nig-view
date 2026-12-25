import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { ALERTS_KEY } from '../api/alerts.ts';
import type { ChatProposal } from '../api/chat.ts';
import { ApiError, apiDelete, apiGet, errorText, type Schemas } from '../api/client.ts';
import { AGENT_LOG_KEY, decideProposal, useAgentLog, type Proposal } from '../api/researchAgent.ts';
import { Button } from '../components/Button.tsx';
import { amountsIn, format, plural } from '../components/formatNumber.ts';
import { ReasonDialog } from '../components/ReasonDialog.tsx';
import { signedPercent as pct } from '../research/format.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './ChatPanel.module.css';
import { bodyOf, proposalTitle, step, type ResearchBody } from './proposals.ts';

type JobOut = Schemas['JobOut'];

const POLL_MS = 1000;
const STATE: Record<Proposal['state'], string> = {
  proposed: 'Proposed',
  approved: 'Watched',
  dismissed: 'Dismissed (still counted)',
};

/** The job's state, or null once it is gone (ended long ago, or ChartLab restarted: a 404). */
async function fetchJob(id: string): Promise<JobOut | null> {
  try {
    return await apiGet(`/planner/jobs/${id}`, (b) => b as JobOut);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  }
}

/**
 * A research run Claude started (XY11, the user's answer 2): NT7's job in the background, its
 * progress and Stop here; once it ends, its survivors as watcher proposals with their holdout
 * evidence. Apply is NT7's Approve (a watcher linked to the holdout) as one undo step, whose Undo
 * sets the proposal back and deletes the watcher; Dismiss asks why and keeps it counted. A run that proposes
 * nothing says so: that is the honest answer.
 */
export function ResearchRunCard({ proposal: p }: { proposal: ChatProposal }) {
  const client = useQueryClient();
  const body = bodyOf<ResearchBody>(p);
  const job = useQuery({
    queryKey: ['planner-job', body.job],
    queryFn: () => fetchJob(body.job),
    refetchInterval: (q) => (q.state.data?.state === 'running' ? POLL_MS : false),
  });
  const running = job.data?.state === 'running';
  const [ended, setEnded] = useState(false);
  // The log follows the run until it has ended (its survivors are there then).
  const log = useAgentLog(ended ? false : POLL_MS);
  const run = log.data?.runs.find((r) => r.id === body.run);
  const done = run !== undefined && (run.finished !== null || run.error !== null);
  // Its job is over and the log no longer has it (pruned, or deleted): nothing more will come.
  // Only a log read after the job was seen over counts (a cached one may predate the run).
  const gone =
    run === undefined &&
    job.isSuccess &&
    !running &&
    log.isSuccess &&
    log.dataUpdatedAt > job.dataUpdatedAt;
  if ((done || gone) !== ended) setEnded(done || gone);
  const survivors = (run?.proposals ?? []).flatMap((id) => {
    const found = log.data?.proposals.find((x) => x.id === id);
    return found === undefined ? [] : [found];
  });
  const [busy, setBusy] = useState<string | null>(null);
  const [dismissing, setDismissing] = useState<Proposal | null>(null);
  const ui = useUiStore.getState();

  const refresh = () => {
    void client.invalidateQueries({ queryKey: AGENT_LOG_KEY });
    void client.invalidateQueries({ queryKey: ALERTS_KEY });
  };
  const failed = (e: unknown) => {
    ui.showError(`The watcher could not be changed (${errorText(e)})`);
  };
  const apply = (x: Proposal) => {
    setBusy(x.id);
    decideProposal(x.id, { state: 'approved' })
      .then(() => {
        refresh();
        step(
          {
            kind: 'action',
            undo: () => {
              decideProposal(x.id, { state: 'proposed' }).then(refresh, failed);
            },
            redo: () => {
              decideProposal(x.id, { state: 'approved' }).then(refresh, failed);
            },
          },
          `watch “${x.title}”`,
        );
      }, failed)
      .finally(() => {
        setBusy(null);
      });
  };

  const status = running
    ? `Running: ${format(job.data?.done_pct, 'percent')} done`
    : gone
      ? 'This run is no longer in the research agent’s log'
      : run === undefined
        ? 'Starting…'
        : run.error !== null
          ? `Ended without a result: ${run.error}`
          : run.finished === null
            ? 'Running…'
            : `Done: ${plural(run.family?.candidates ?? 0, 'candidate')} on ${plural(run.studied, 'symbol')}, ${plural(survivors.length, 'survivor')}`;

  return (
    <section
      className={styles.card}
      data-state={p.state}
      aria-label={`Claude's research run: ${proposalTitle(p)}`}
    >
      <div className={styles.cardTitle}>{proposalTitle(p)}</div>
      {p.reason !== '' && <div dir="auto">{amountsIn(p.reason)}</div>}
      <div className={styles.cardActions} role="status">
        <span className={styles.muted}>{status}</span>
        {running && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              void apiDelete(`/planner/jobs/${body.job}`).then(() => job.refetch());
            }}
          >
            Stop
          </Button>
        )}
      </div>
      {done && run.error === null && survivors.length === 0 && (
        <p className={styles.muted}>
          No condition survived the holdout and the family test: that is the honest answer.
        </p>
      )}
      {survivors.map((x) => {
        const h = x.evidence.holdout;
        return (
          <article key={x.id} className={styles.card} aria-label={`Survivor: ${x.title}`}>
            <div className={styles.cardTitle}>Watch “{x.title}”</div>
            <ul className={styles.basis} data-digits>
              <li>
                {`Holdout: mean net ${pct(h.mean_net)} over ${plural(h.n, 'occurrence')}`}
                {h.mean_ci ? ` (${pct(h.mean_ci.low)} to ${pct(h.mean_ci.high)})` : ''}
              </li>
              <li>
                {`q ${format(x.evidence.q, 'stat')}, Deflated Sharpe ${format(x.evidence.dsr, 'stat')}`}
              </li>
              <li>
                {`Chosen from ${plural(x.family.candidates, 'candidate')}, ${format(x.family.tried, 'count')} ever tried`}
                <span className={styles.muted}> · from the research run</span>
              </li>
            </ul>
            {x.state === 'proposed' ? (
              <div className={styles.cardActions}>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={busy !== null}
                  onClick={() => {
                    apply(x);
                  }}
                >
                  Apply
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={busy !== null}
                  onClick={() => {
                    setDismissing(x);
                  }}
                >
                  Dismiss
                </Button>
              </div>
            ) : (
              <p className={styles.muted}>{STATE[x.state]}.</p>
            )}
          </article>
        );
      })}
      {dismissing !== null && (
        <ReasonDialog
          title="Dismiss the survivor"
          message={`Dismiss “${dismissing.title}”? It stays in the research agent's log and is still counted.`}
          confirmLabel="Dismiss the survivor"
          onSubmit={(reason) =>
            decideProposal(dismissing.id, { state: 'dismissed', reason }).then(refresh)
          }
          onClose={() => {
            setDismissing(null);
          }}
        />
      )}
    </section>
  );
}
