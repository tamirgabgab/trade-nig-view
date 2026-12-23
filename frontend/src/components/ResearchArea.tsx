import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { useAssistantInfo, type Usage } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { proposeIdeas, useIdeas } from '../api/ideas.ts';
import { withCalc } from '../api/calc.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { ClaudeOptions } from './ClaudeOptions.tsx';
import { ClaudeMeter } from './ClaudeMeter.tsx';
import { usageText } from './claudeUsage.ts';
import { format } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';
import f from './ForecastPanel.module.css';
import { IdeaCard, type UseIdea } from './IdeaCard.tsx';
import styles from './StrategyPanel.module.css';
import { useChartSignals } from './useChartSignals.ts';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';
import { useClaudeChoice } from './useClaudeChoice.ts';

const COUNTS = [3, 4, 5];

/**
 * The Research area (P4 C3, ADR 0043): a goal in words; Claude proposes 3 to 5 ideas from the
 * in-sample results only (the first 70% of the bars by default, Settings › Calculations, with
 * neither the symbol nor the dates); the backend tests each one on the rest too and saves it. Every idea is counted, by goal and
 * symbol, deleted ones included.
 */
export function ResearchArea({ onUse }: { onUse: UseIdea }) {
  const info = useAssistantInfo();
  const ideas = useIdeas();
  const profile = useStrategyStore((s) => s.profile);
  const current = useStrategyStore((s) => s.current);
  const settings = useStrategyStore((s) => s.settings);
  const holdout_pct = useSettingsStore((s) => s.calculations.holdout_pct);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const { onDecision } = useChartSignals();
  const client = useQueryClient();
  const [goal, setGoal] = useState('');
  const [count, setCount] = useState(3);
  const [base, setBase] = useState(true);
  const { model, effort, setModel, setEffort } = useClaudeChoice('ideas');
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
      settings: withCalc(settings),
      holdout_pct,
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
      {/* Claude off: said once, under the tab's anchor menu (UX8). */}
      {info.data?.enabled === false ? null : (
        <>
          <label className={styles.stack}>
            Your goal
            <textarea
              className={styles.describe}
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
              Number of ideas
              <select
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
            <Button
              size="sm"
              disabled={pending || goal.trim() === '' || info.data === undefined}
              onClick={propose}
            >
              Propose ideas
            </Button>
          </div>
          <p className={f.note}>
            On {symbolName(symbol)}, at the backtest&apos;s costs. Claude sees the first{' '}
            {format(100 - holdout_pct, 'count')}% of the bars only; each idea is then tested on the
            rest. <LearnLink target="guide-strategies#ideas">How ideas are tested</LearnLink>
          </p>
        </>
      )}
      {info.data?.enabled === true && <ClaudeMeter pending={pending} />}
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
      {ideas.data?.length === 0 && info.data?.enabled === false && (
        <p className={f.note}>No ideas yet.</p>
      )}
      {(ideas.data ?? []).map((item) => (
        <IdeaCard key={item.id} item={item} onUse={onUse} />
      ))}
    </div>
  );
}
