import { useQueryClient } from '@tanstack/react-query';
import { Fragment, useState } from 'react';

import type { DraftRun } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { deleteIdea, type IdeaOut } from '../api/ideas.ts';
import type { Strategy } from '../api/strategies.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import f from './ForecastPanel.module.css';
import { MetricsTable } from './MetricsTable.tsx';
import styles from './StrategyPanel.module.css';
import { StrategyRules } from './StrategyRules.tsx';

/** Into the tab: the strategy, its name, the run (symbol, bars, dates) and what to tell the user. */
export type UseIdea = (strategy: Strategy, name: string, run: DraftRun, note: string) => void;

/**
 * One idea of the Research area (C3, ADR 0043): its rules in words and as rules, why and its
 * risks, its results in sample (Claude saw them) and out of sample (never sent to Claude) against
 * buy-and-hold, the warnings, and how many ideas were tried for its goal on its symbol.
 */
export function IdeaCard({ item, onUse }: { item: IdeaOut; onUse: UseIdea }) {
  const { idea, tried } = item;
  const { split: s, strategy, in_sample: inside, out_of_sample: outside } = idea;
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
    if (strategy === null) return;
    const run = { symbol: idea.symbol, interval: idea.interval, start: s.first, end };
    onUse(strategy, idea.name, run, note);
  };
  /** The idea over its whole range, in the results panel, the split marked. */
  const results = () => {
    if (strategy === null) return;
    take(s.last, `Idea “${idea.name}”: its results are under the chart.`);
    const costs = idea.settings;
    useStrategyStore.getState().showRun({
      query: {
        symbol: idea.symbol,
        interval: idea.interval,
        strategy,
        settings: {
          capital: costs.capital,
          cost_pct: costs.cost_pct,
          per_unit: costs.per_unit,
          per_fill: costs.per_fill,
          slippage_bps: costs.slippage_bps,
          slippage_range_pct: costs.slippage_range_pct,
          borrow_pct: costs.borrow_pct,
        },
        start: s.first,
        until: s.last,
      },
      split: s.split,
    });
  };

  return (
    <section className={styles.answer} aria-label={`Idea: ${idea.name}`}>
      <h4 className={styles.subheading} dir="auto">
        {idea.name}
      </h4>
      <p className={f.note}>
        {idea.symbol}, {idea.interval} bars, {idea.settings.cost_pct}% a fill · {tried}{' '}
        {tried === 1 ? 'idea' : 'ideas'} tried for this goal on {idea.symbol} (failed and deleted
        ones too)
      </p>
      <p dir="auto">{idea.summary}</p>
      <p dir="auto">{idea.why}</p>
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
      {strategy === null || inside === null || outside === null ? (
        <p className={styles.error} role="alert">
          Not tested: {idea.error ?? 'unknown error'}
        </p>
      ) : (
        <>
          <StrategyRules strategy={strategy} />
          {(
            [
              [
                'In sample',
                inside,
                `${s.first} to ${s.in_sample_until} (${s.in_sample_bars} bars), the results Claude saw`,
              ],
              [
                'Out of sample',
                outside,
                `${s.split} to ${s.last} (${s.out_of_sample_bars} bars), never sent to Claude`,
              ],
            ] as const
          ).map(([title, o, when]) => (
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
        {strategy !== null && (
          <>
            <button type="button" className={f.button} onClick={results}>
              Results
            </button>
            <button
              type="button"
              className={f.button}
              onClick={() => {
                take(s.last, `Idea “${idea.name}” in the tab: run the backtest.`);
              }}
            >
              Show on chart
            </button>
            <button
              type="button"
              className={f.button}
              onClick={() => {
                take(
                  s.in_sample_until,
                  `Idea “${idea.name}” in sample only, to ${s.in_sample_until}: run the backtest, then Research.`,
                );
              }}
            >
              Research deeper (in sample)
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
