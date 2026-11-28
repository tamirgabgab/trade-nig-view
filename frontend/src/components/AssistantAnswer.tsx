import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { savePython, type DraftRun, type TranslateResult } from '../api/assistant.ts';
import type { RulesStrategy } from '../api/strategies.ts';
import f from './ForecastPanel.module.css';
import styles from './StrategyPanel.module.css';
import { StrategyRules } from './StrategyRules.tsx';

const count = (n: number) => n.toLocaleString('en-US');
const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e));

function runText(run: DraftRun): string {
  const symbol = run.symbol ?? "the chart's symbol";
  const bars = run.interval ?? "the profile's default";
  return `${symbol}, ${bars} bars, from ${run.start ?? 'the first bar'} to ${run.end ?? 'the last bar'}`;
}

/** Claude's answer: what it understood, its assumptions and questions, the rules (to take into the
 * tab) or a Python file (to read, then save), the run it suggests, and what the answer cost. */
export function AssistantAnswer({
  result,
  modelLabel,
  onUse,
}: {
  result: TranslateResult;
  modelLabel: string;
  onUse: (strategy: RulesStrategy, name: string, run: DraftRun) => void;
}) {
  const { translation: t, usage: u } = result;
  const client = useQueryClient();
  const [module, setModule] = useState(t.python?.module ?? '');
  const [read, setRead] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const cost =
    u.cost_usd === null
      ? ''
      : u.cost_usd < 0.01
        ? ' · under $0.01'
        : ` · about $${u.cost_usd.toFixed(2)}`;

  const save = (code: string) => {
    savePython(module, code).then(
      () => {
        setMessage(`Saved strategies/${module}.py: choose it under Python files.`);
        void client.invalidateQueries({ queryKey: ['strategies'] });
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  return (
    <section className={styles.answer} aria-label="Claude's answer">
      <p dir="auto">{t.understood}</p>
      {t.assumptions.length > 0 && (
        <>
          <h4 className={styles.subheading}>Assumptions</h4>
          <ul className={styles.points} dir="auto">
            {t.assumptions.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </>
      )}
      {t.questions.length > 0 && (
        <>
          <h4 className={styles.subheading}>Open questions</h4>
          <ul className={styles.points} dir="auto">
            {t.questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </>
      )}
      {t.strategy !== null && (
        <>
          <StrategyRules strategy={t.strategy} />
          <p className={f.note}>Run on {runText(t.run)}.</p>
          <button
            type="button"
            className={f.button}
            onClick={() => {
              if (t.strategy !== null) onUse(t.strategy, t.name, t.run);
            }}
          >
            Use this strategy
          </button>
        </>
      )}
      {t.python !== null && (
        <>
          <p className={f.note}>
            Rules cannot express this, so Claude wrote a Python file. Read it: it runs inside the
            app with your rights, without a sandbox.
          </p>
          <pre className={styles.code} aria-label="Proposed Python file">
            {t.python.code}
          </pre>
          <div className={styles.actions}>
            <label className={f.field}>
              File name
              <input
                className={f.input}
                value={module}
                onChange={(event) => {
                  setModule(event.target.value);
                }}
              />
            </label>
            <label className={f.check}>
              <input
                type="checkbox"
                checked={read}
                onChange={(event) => {
                  setRead(event.target.checked);
                }}
              />
              I have read this code
            </label>
            <button
              type="button"
              className={f.button}
              disabled={!read || module === ''}
              onClick={() => {
                if (t.python !== null) save(t.python.code);
              }}
            >
              Save to strategies/
            </button>
          </div>
        </>
      )}
      {message !== null && (
        <p className={f.note} role="status">
          {message}
        </p>
      )}
      <p className={f.note}>
        {count(u.input_tokens)} in · {count(u.output_tokens)} out · {count(u.cache_read_tokens)}{' '}
        from cache{cost} · {modelLabel}
        {u.calls > 1 ? ' · corrected once' : ''}
      </p>
    </section>
  );
}
