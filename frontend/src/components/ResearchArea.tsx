import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { useAssistantInfo, type Effort, type ModelId, type Usage } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { proposeIdeas, useIdeas } from '../api/ideas.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { ClaudeOptions } from './ClaudeOptions.tsx';
import { usageText } from './claudeUsage.ts';
import { costsText } from './strategyText.ts';
import f from './ForecastPanel.module.css';
import { IdeaCard, type UseIdea } from './IdeaCard.tsx';
import styles from './StrategyPanel.module.css';
import { useChartSignals } from './useChartSignals.ts';

const COUNTS = [3, 4, 5];

/**
 * The Research area (P4 C3, ADR 0043): a goal in words; Claude proposes 3 to 5 ideas from the
 * in-sample results only (the first 70 % of the bars, with neither the symbol nor the dates); the
 * backend tests each one on the last 30 % too and saves it. Every idea is counted, by goal and
 * symbol, deleted ones included.
 */
export function ResearchArea({ onUse }: { onUse: UseIdea }) {
  const info = useAssistantInfo();
  const ideas = useIdeas();
  const profile = useStrategyStore((s) => s.profile);
  const current = useStrategyStore((s) => s.current);
  const settings = useStrategyStore((s) => s.settings);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const { onDecision } = useChartSignals();
  const client = useQueryClient();
  const [goal, setGoal] = useState('');
  const [count, setCount] = useState(3);
  const [base, setBase] = useState(true);
  const [model, setModel] = useState<ModelId>('claude-opus-5-5');
  const [effort, setEffort] = useState<Effort>('medium');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const models = info.data?.models ?? [];

  const propose = () => {
    setPending(true);
    setError(null);
    proposeIdeas({
      goal: goal.trim(),
      count,
      symbol,
      profile,
      interval: onDecision ? interval : null,
      start: current?.range?.start ?? null,
      until: current?.range?.until ?? null,
      settings,
      base: base && current !== null ? current.strategy : null,
      model,
      effort,
    })
      .then(
        (r) => {
          setUsage(r.usage);
          void client.invalidateQueries({ queryKey: ['ideas'] });
        },
        (e: unknown) => {
          setError(errorText(e));
        },
      )
      .finally(() => {
        setPending(false);
      });
  };

  return (
    <div className={f.section}>
      <h3 className={f.heading}>Research area</h3>
      {info.data?.enabled === false ? (
        <p className={f.note}>
          Claude is off: put ANTHROPIC_API_KEY=&lt;your key&gt; in the .env file at the repo root
          and restart the app.
        </p>
      ) : (
        <>
          <label className={styles.stack}>
            Your goal
            <textarea
              className={`${f.input} ${styles.describe}`}
              value={goal}
              maxLength={2000}
              rows={2}
              onChange={(event) => {
                setGoal(event.target.value);
              }}
            />
          </label>
          <div className={styles.actions}>
            <ClaudeOptions
              models={models}
              model={model}
              effort={effort}
              onModel={setModel}
              onEffort={setEffort}
            />
            <label className={f.field}>
              Ideas
              <select
                className={f.select}
                value={count}
                onChange={(event) => {
                  setCount(Number(event.target.value));
                }}
              >
                {COUNTS.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            {current !== null && (
              <label className={f.check}>
                <input
                  type="checkbox"
                  checked={base}
                  onChange={(event) => {
                    setBase(event.target.checked);
                  }}
                />
                From “{current.name}”
              </label>
            )}
            <button
              type="button"
              className={f.button}
              disabled={pending || goal.trim() === '' || info.data === undefined}
              onClick={propose}
            >
              Propose ideas
            </button>
          </div>
          <p className={f.note}>
            On {symbol}, at {costsText(settings)} as in the backtest. Claude sees the results of the
            first 70% of the bars only, and neither the symbol nor the dates; each idea is then
            tested on the last 30% too. Every idea is saved and counted.
          </p>
        </>
      )}
      {pending && (
        <p className={f.note} role="status">
          Claude is proposing ideas, then each one is tested: tens of seconds…
        </p>
      )}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {usage !== null && (
        <p className={f.note}>
          {usageText(usage, models.find((m) => m.id === usage.model)?.label ?? usage.model)}
        </p>
      )}
      {ideas.isError && (
        <p className={styles.error} role="alert">
          {errorText(ideas.error)}
        </p>
      )}
      {(ideas.data ?? []).map((item) => (
        <IdeaCard key={item.id} item={item} onUse={onUse} />
      ))}
    </div>
  );
}
