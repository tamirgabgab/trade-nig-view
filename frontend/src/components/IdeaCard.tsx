import { useQueryClient } from '@tanstack/react-query';
import { Fragment, useState } from 'react';

import type { DraftRun } from '../api/assistant.ts';
import { backtestKey, retryFailed, type Metrics } from '../api/backtest.ts';
import { errorText } from '../api/client.ts';
import { walkKey } from '../api/evaluate.ts';
import { deleteIdea, type IdeaOut } from '../api/ideas.ts';
import type { Strategy } from '../api/strategies.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import { trialsText } from './evaluationText.ts';
import f from './ForecastPanel.module.css';
import { MetricsTable } from './MetricsTable.tsx';
import styles from './StrategyPanel.module.css';
import { StrategyRules } from './StrategyRules.tsx';
import { datesIn } from './calendar.ts';

/** Into the tab: the strategy, its name, the run (symbol, bars, dates) and what to tell the user. */
export type UseIdea = (strategy: Strategy, name: string, run: DraftRun, note: string) => void;

type Outcome = [title: string, results: { strategy: Metrics; buy_and_hold: Metrics }, when: string];

/**
 * One idea of the Research area (C3, ADR 0043): its rules in words and as rules, why and its
 * risks, its results in sample (Claude saw them) and out of sample (never sent to Claude) against
 * buy-and-hold, the warnings, and how many ideas were tried for its goal on its symbol. A sweep's
 * or a walk-forward's point (B4) shows its one run and the trials of its rules instead; a review's
 * hypothesis (AG7) its rules, walked on its profile's leaderboard.
 */
export function IdeaCard({ item, onUse }: { item: IdeaOut; onUse: UseIdea }) {
  const { idea, tried } = item;
  const { split: s, strategy, in_sample: inside, out_of_sample: outside } = idea;
  const first = s?.first ?? idea.first ?? null;
  const last = s?.last ?? idea.last ?? null;
  const client = useQueryClient();
  const [deleting, setDeleting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const remove = () => {
    setDeleting(false);
    deleteIdea(item.id, item.revision).then(
      () => void client.invalidateQueries({ queryKey: ['ideas'] }),
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };
  const take = (end: string, note: string) => {
    if (strategy === null || first === null) return;
    onUse(
      strategy,
      idea.name,
      { symbol: idea.symbol, interval: idea.interval, start: first, end },
      note,
    );
  };
  const query = (until: string | null) =>
    strategy === null
      ? null
      : {
          symbol: idea.symbol,
          interval: idea.interval,
          strategy,
          settings: idea.settings, // the costs it was tested at (and its decision settings)
          start: first,
          until,
        };
  /** The idea over its whole range, in the results panel, the split marked. */
  const results = () => {
    const q = query(last);
    if (q === null || last === null) return;
    take(last, `Idea “${idea.name}”: its results are under the chart.`);
    retryFailed(client, backtestKey(q));
    useStrategyStore.getState().showRun({ query: q, split: s?.split ?? null });
  };
  /** Each year chosen on the three before it (the first two numbers moved), in the panel. */
  const walkForward = () => {
    const q = query(last);
    if (q === null) return;
    const walk = {
      ...q,
      axes: [],
      metric: 'sharpe' as const,
      name: idea.name,
      in_sample_years: 3,
      out_of_sample_years: 1,
      anchored: false,
    };
    retryFailed(client, walkKey(walk));
    useStrategyStore.getState().showWalk(walk);
  };

  const outcomes: Outcome[] = [];
  if (inside !== null) {
    outcomes.push(
      s === null
        ? [
            'Whole range',
            inside,
            `${datesIn(first ?? '')} to ${datesIn(last ?? '')}, every point of the sweep ran on it`,
          ]
        : [
            'In sample',
            inside,
            `${datesIn(s.first)} to ${datesIn(s.in_sample_until)} (${String(s.in_sample_bars)} bars), the results Claude saw`,
          ],
    );
  }
  if (outside !== null && s !== null) {
    const how =
      idea.source === 'walk_forward'
        ? 'each window chose on the years before it'
        : 'never sent to Claude';
    outcomes.push([
      'Out of sample',
      outside,
      `${datesIn(s.split)} to ${datesIn(s.last)} (${String(s.out_of_sample_bars)} bars), ${how}`,
    ]);
  }

  return (
    <section className={styles.answer} aria-label={`Idea: ${idea.name}`}>
      <h4 className={styles.subheading} dir="auto">
        {idea.name}
      </h4>
      <p className={f.note}>
        {idea.symbol}, {idea.interval} bars, {idea.settings.cost_pct}% a fill ·{' '}
        {idea.source === 'claude'
          ? `${String(tried)} ${tried === 1 ? 'idea' : 'ideas'} tried for this goal on ${idea.symbol} (failed and deleted ones too)`
          : idea.source === 'review'
            ? "A review's hypothesis: walked forward on its profile's leaderboard, every configuration counted (Agents, Reviews)"
            : trialsText(idea.trials ?? 0, idea.deflated_sharpe, idea.symbol)}
      </p>
      <p dir="auto">{datesIn(idea.summary)}</p>
      <p dir="auto">{datesIn(idea.why)}</p>
      {idea.risks.length > 0 && (
        <>
          <h4 className={styles.subheading}>Risks</h4>
          <ul className={styles.points} dir="auto">
            {idea.risks.map((risk, i) => (
              <li key={i}>{risk}</li>
            ))}
          </ul>
        </>
      )}
      {idea.source === 'review' && strategy?.kind === 'rules' ? (
        <StrategyRules strategy={strategy} />
      ) : strategy === null || outcomes.length === 0 ? (
        <p className={styles.error} role="alert">
          Not tested: {idea.error ?? 'unknown error'}
        </p>
      ) : (
        <>
          {strategy.kind === 'rules' ? (
            <StrategyRules strategy={strategy} />
          ) : (
            <p className={f.note}>
              The Python file {strategy.module}.py, with{' '}
              {Object.entries(strategy.params ?? {})
                .map(([k, v]) => `${k} ${String(v)}`)
                .join(', ') || 'its defaults'}
              .
            </p>
          )}
          {outcomes.map(([title, o, when]) => (
            <Fragment key={title}>
              <h4 className={styles.subheading}>
                {title}: {when}
              </h4>
              <MetricsTable
                label={`${idea.name}: ${title.toLowerCase()}`}
                strategy={o.strategy}
                held={o.buy_and_hold}
                brief
              />
            </Fragment>
          ))}
          {idea.warnings.length > 0 && (
            <ul className={`${styles.points} ${styles.error}`} aria-label="Warnings">
              {idea.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          )}
        </>
      )}
      <div className={styles.actions}>
        {strategy !== null && first !== null && last !== null && (
          <>
            <button type="button" className={f.button} onClick={results}>
              Results
            </button>
            <button
              type="button"
              className={f.button}
              onClick={() => {
                take(last, `Idea “${idea.name}” in the tab: run the backtest.`);
              }}
            >
              Show on chart
            </button>
            {s !== null && (
              <button
                type="button"
                className={f.button}
                onClick={() => {
                  take(
                    s.in_sample_until,
                    `Idea “${idea.name}” in sample only, to ${datesIn(s.in_sample_until)}: run the backtest, then Research.`,
                  );
                }}
              >
                Research deeper (in sample)
              </button>
            )}
            <button type="button" className={f.button} onClick={walkForward}>
              Walk-forward
            </button>
          </>
        )}
        <button
          type="button"
          className={f.button}
          onClick={() => {
            setDeleting(true);
          }}
        >
          Delete idea
        </button>
      </div>
      {message !== null && (
        <p className={f.note} role="status">
          {message}
        </p>
      )}
      {deleting && (
        <ConfirmDialog
          title={`Delete the idea “${idea.name}”?`}
          message="It leaves the list and stays counted among the ideas tried for its goal."
          confirmLabel="Delete idea"
          onConfirm={remove}
          onCancel={() => {
            setDeleting(false);
          }}
        />
      )}
    </section>
  );
}
