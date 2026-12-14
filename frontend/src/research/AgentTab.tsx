import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { isStopped, type JobProgress } from '../api/jobs.ts';
import {
  AGENT_LOG_KEY,
  runAgent,
  useAgentLog,
  type AgentRequest,
  type AgentRun,
  type Template,
} from '../api/researchAgent.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { Button } from '../components/Button.tsx';
import { computedAgo } from '../components/formatClock.ts';
import { format, plural } from '../components/formatNumber.ts';
import { NumberField } from '../components/NumberField.tsx';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { PlannerProgress } from '../planner/PlannerProgress.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { dayOf, signedPercent as pct } from './format.ts';
import { ProposalCard } from './ProposalCard.tsx';
import styles from './Research.module.css';

const SYMBOLS = '\u0000symbols';
const UNIVERSE = '\u0000trading';
const RESEARCH = '\u0000research';
const TEMPLATES: [Template, string][] = [
  ['level', 'An output against a level'],
  ['versus', 'An output against an output'],
  ['cross', 'A cross'],
  ['zscore', 'A z-score'],
  ['trend', 'Rising or falling'],
  ['time', 'The time (weekday, month)'],
];
const count = (n: number) => format(n, 'count');
const stat = (x: number | null | undefined) => format(x, 'stat');

/** A run's facts and its finalists that were not proposed, with the gate each failed. */
function RunFacts({ run }: { run: AgentRun }) {
  const zone = useDisplayTimeZone();
  const notes = run.notes ?? [];
  const finalists = run.finalists ?? [];
  return (
    <>
      <dl className={styles.facts} aria-label="The run">
        <dt>Run</dt>
        <dd>
          {`${run.nightly ? 'Nightly, ' : ''}${run.finished == null ? 'running' : computedAgo(run.finished, zone)}; ${run.request.side}, ${plural(run.horizon, 'bar')}`}
        </dd>
        <dt>Space</dt>
        <dd>{run.seeded}</dd>
        {run.family != null && (
          <>
            <dt>Symbols</dt>
            <dd>{`${count(run.studied)} studied of ${count(run.set_size)}`}</dd>
            <dt>Holdout</dt>
            <dd>
              {`From ${run.holdout_from == null ? '—' : dayOf(run.holdout_from, zone)} (kept since the first run, then ${format(run.holdout_pct, 'count')}% of the bars); ${plural(run.family.holdout_runs, 'run')} looked at it`}
            </dd>
            <dt>Candidates</dt>
            <dd>
              {`${count(run.family.candidates)} in this run, ${count(run.family.finalists)} to the holdout, ${count(run.family.tried)} ever tried on this set, side and horizon; ${plural((run.proposals ?? []).length, 'proposal')}`}
            </dd>
          </>
        )}
        {notes.length > 0 && (
          <>
            <dt>Notes</dt>
            <dd>{notes.join('; ')}</dd>
          </>
        )}
      </dl>
      {run.error != null && (
        <p className={styles.error} role="alert">
          {run.error}
        </p>
      )}
      {run.survivorship !== '' && <p className={styles.note}>{run.survivorship}</p>}
      {finalists.length > 0 && (
        <div className={styles.matrixFrame}>
          <table className={styles.table} aria-label="The other finalists">
            <thead>
              <tr>
                <th scope="col">Finalist</th>
                <th scope="col">Discovery n</th>
                <th scope="col">Discovery t</th>
                <th scope="col">Holdout n</th>
                <th scope="col">Holdout mean net</th>
                <th scope="col">q</th>
                <th scope="col" className={styles.note}>
                  Why not
                </th>
              </tr>
            </thead>
            <tbody data-digits>
              {finalists.map((f) => (
                <tr key={f.expression}>
                  <th scope="row" title={f.expression}>
                    {f.title}
                  </th>
                  <td>{count(f.evidence.discovery.n)}</td>
                  <td>{stat(f.evidence.discovery.t)}</td>
                  <td>{count(f.evidence.holdout.n)}</td>
                  <td>{pct(f.evidence.holdout.mean_net)}</td>
                  <td>{stat(f.evidence.q)}</td>
                  <td className={styles.note}>{f.evidence.why_not ?? 'survived'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

/**
 * The research agent (NT7, ADR 0170): it searches a closed space of conditions on a set (the
 * templates asked, Claude's narrowing toward a goal, QB8's features), tests the best on a holdout
 * the search never saw and proposes the survivors, each with the evidence for and against;
 * Approve makes an NT2 watcher with an NT4 follow-up, Dismiss keeps it in the log.
 */
export function AgentTab() {
  const q = useSettingsStore((s) => s.quant);
  const watchlists = useWatchlists().data ?? [];
  const log = useAgentLog();
  const client = useQueryClient();
  const [setChoice, setSetChoice] = useState(UNIVERSE);
  const [symbols, setSymbols] = useState('SPY');
  const [side, setSide] = useState<AgentRequest['side']>('long');
  const [horizon, setHorizon] = useState<number | null>(null);
  const [budget, setBudget] = useState<number | null>(null);
  const [goal, setGoal] = useState('');
  const [qb8, setQb8] = useState(false);
  const [templates, setTemplates] = useState<Template[]>(TEMPLATES.map(([t]) => t));
  const [shown, setShown] = useState<'proposed' | 'all'>('proposed');
  const [result, setResult] = useState<AgentRun | null>(null);
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  const request = (): AgentRequest => ({
    set:
      setChoice === SYMBOLS
        ? {
            kind: 'symbols',
            symbols: symbols
              .split(/[\s,]+/)
              .filter(Boolean)
              .map((s) => s.toUpperCase()),
          }
        : setChoice === UNIVERSE
          ? { kind: 'universe' }
          : setChoice === RESEARCH
            ? { kind: 'research' }
            : { kind: 'watchlist', watchlist: setChoice },
    side,
    horizon,
    budget,
    goal: goal.trim(),
    qb8,
    templates,
  });
  const run = async () => {
    if (controller.current !== null) return;
    const next = new AbortController();
    controller.current = next;
    setRunning(true);
    setError(null);
    setProgress(null);
    setResult(null);
    try {
      setResult(await runAgent(request(), { signal: next.signal, onProgress: setProgress }));
    } catch (cause) {
      if (!isStopped(cause)) setError(errorText(cause));
    } finally {
      controller.current = null;
      setRunning(false);
      void client.invalidateQueries({ queryKey: AGENT_LOG_KEY });
    }
  };

  const runs = log.data?.runs ?? [];
  // The log's newest when it is newer (a nightly run that ended later).
  const newest = runs[0];
  const last =
    result !== null && (newest === undefined || result.started >= newest.started)
      ? result
      : (newest ?? null);
  const proposals = (log.data?.proposals ?? []).filter(
    (p) => shown === 'all' || p.state === 'proposed' || p.flagged,
  );

  return (
    <div className={styles.page}>
      <div className={styles.bar}>
        <label className={styles.field}>
          Set
          <select
            value={setChoice}
            onChange={(event) => {
              setSetChoice(event.target.value);
            }}
          >
            <option value={UNIVERSE}>The trading universe</option>
            <option value={RESEARCH}>The research universe</option>
            <option value={SYMBOLS}>Symbols</option>
            {watchlists.map((w) => (
              <option key={w.name} value={w.name}>
                Watchlist: {w.name}
              </option>
            ))}
          </select>
        </label>
        {setChoice === SYMBOLS && (
          <label className={styles.field}>
            Symbols
            <input
              value={symbols}
              onChange={(event) => {
                setSymbols(event.target.value);
              }}
            />
          </label>
        )}
        <label className={styles.field}>
          Side
          <select
            value={side}
            onChange={(event) => {
              setSide(event.target.value as AgentRequest['side']);
            }}
          >
            <option value="long">Long</option>
            <option value="short">Short</option>
          </select>
        </label>
        <NumberField
          label="Horizon"
          unit="bars"
          value={horizon ?? q.agent_horizon}
          min={1}
          max={252}
          step={1}
          kind="count"
          onCommit={(n) => {
            setHorizon(Math.round(n));
          }}
        />
        <NumberField
          label="Candidates"
          value={budget ?? q.agent_budget}
          min={50}
          max={10000}
          step={50}
          kind="count"
          onCommit={(n) => {
            setBudget(Math.round(n));
          }}
        />
      </div>
      <fieldset className={styles.toggles}>
        <legend>Templates</legend>
        {TEMPLATES.map(([t, name]) => (
          <label key={t}>
            <input
              type="checkbox"
              checked={templates.includes(t)}
              onChange={(event) => {
                setTemplates((all) =>
                  event.target.checked ? [...all, t] : all.filter((x) => x !== t),
                );
              }}
            />
            {name}
          </label>
        ))}
        <label>
          <input
            type="checkbox"
            checked={qb8}
            onChange={(event) => {
              setQb8(event.target.checked);
            }}
          />
          QB8&apos;s features
        </label>
      </fieldset>
      <div className={styles.bar}>
        <label className={styles.field}>
          Goal for Claude (optional)
          <input
            value={goal}
            maxLength={500}
            placeholder="e.g. short-term mean reversion after a drop"
            onChange={(event) => {
              setGoal(event.target.value);
            }}
          />
        </label>
        <Button
          variant="primary"
          onClick={() => {
            void run();
          }}
          disabled={running || (templates.length === 0 && !qb8)}
        >
          Run the agent
        </Button>
      </div>
      <p className={styles.note}>
        Claude reads the goal only, never a symbol, date or bar, and picks templates and indicator
        families for the search. The holdout share, the finalists and the most proposals are
        Settings › Quant’s; the costs are the backtests’. Paper research: a proposal is a condition
        to watch, never an order.
      </p>
      {running && (
        <PlannerProgress
          label="Research agent"
          progress={progress}
          onCancel={() => {
            controller.current?.abort();
          }}
        />
      )}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      {last !== null && (
        <>
          <h3 className={styles.subhead}>The last run</h3>
          <RunFacts run={last} />
        </>
      )}

      <div className={styles.bar}>
        <h3 className={styles.subhead}>Proposals</h3>
        <label className={styles.field}>
          Show
          <select
            value={shown}
            onChange={(event) => {
              setShown(event.target.value as 'proposed' | 'all');
            }}
          >
            <option value="proposed">Waiting and flagged</option>
            <option value="all">All, decided ones too</option>
          </select>
        </label>
      </div>
      {log.isError && (
        <p className={styles.error} role="alert">
          {errorText(log.error)}
        </p>
      )}
      {proposals.length === 0 ? (
        <p className={styles.note}>
          No proposal to show: most runs propose nothing, which is the honest answer when nothing
          survives the holdout.
        </p>
      ) : (
        proposals.map((p) => <ProposalCard key={p.id} p={p} />)
      )}
    </div>
  );
}
