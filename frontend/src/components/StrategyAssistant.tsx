import { useState } from 'react';

import {
  translate,
  useAssistantInfo,
  type DraftRun,
  type Effort,
  type ModelId,
  type TranslateResult,
  type Turn,
} from '../api/assistant.ts';
import type { Strategy } from '../api/strategies.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { AssistantAnswer } from './AssistantAnswer.tsx';
import f from './ForecastPanel.module.css';
import styles from './StrategyPanel.module.css';

const EFFORTS: Effort[] = ['low', 'medium', 'high'];
/** The turns the backend takes back (20 answers). */
const MAX_TURNS = 40;

const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e));

/**
 * "Describe a strategy" (P4 C1, ADR 0039): the text goes to Claude through the backend, which
 * answers with rules (or a Python file to read), what it understood, its assumptions and its
 * questions. Nothing runs until the user takes the strategy and runs the backtest; a correction in
 * words continues the same conversation (kept in this tab only).
 */
export function StrategyAssistant({
  onUse,
}: {
  onUse: (strategy: Strategy, name: string, run: DraftRun) => void;
}) {
  const info = useAssistantInfo();
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const profile = useStrategyStore((s) => s.profile);
  const [text, setText] = useState('');
  const [model, setModel] = useState<ModelId>('claude-opus-5-5');
  const [effort, setEffort] = useState<Effort>('medium');
  const [history, setHistory] = useState<Turn[]>([]);
  const [result, setResult] = useState<TranslateResult | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (info.data?.enabled === false) {
    return (
      <div className={f.section}>
        <h3 className={f.heading}>Describe a strategy</h3>
        <p className={f.note}>
          Claude is off: put ANTHROPIC_API_KEY=&lt;your key&gt; in the .env file at the repo root
          and restart the app.
        </p>
      </div>
    );
  }

  const send = () => {
    setPending(true);
    setError(null);
    translate({ text: text.trim(), model, effort, history, symbol, interval, profile }).then(
      (r) => {
        setResult(r);
        setHistory(r.history);
        setText('');
        setPending(false);
      },
      (e: unknown) => {
        setError(errorText(e));
        setPending(false);
      },
    );
  };

  const models = info.data?.models ?? [];
  const full = history.length >= MAX_TURNS;
  const label = models.find((m) => m.id === result?.usage.model)?.label;
  return (
    <div className={f.section}>
      <h3 className={f.heading}>Describe a strategy</h3>
      <label className={styles.stack}>
        {history.length === 0 ? 'In your own words' : 'A correction'}
        <textarea
          className={`${f.input} ${styles.describe}`}
          value={text}
          maxLength={4000}
          rows={3}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
      </label>
      <div className={styles.actions}>
        <label className={f.field}>
          Model
          <select
            className={f.select}
            value={model}
            onChange={(event) => {
              setModel(models.find((m) => m.id === event.target.value)?.id ?? model);
            }}
          >
            {models.map((m) => (
              <option key={m.id} value={m.id}>
                {m.label}
              </option>
            ))}
          </select>
        </label>
        <label className={f.field}>
          Effort
          <select
            className={f.select}
            value={effort}
            onChange={(event) => {
              setEffort(EFFORTS.find((e) => e === event.target.value) ?? effort);
            }}
          >
            {EFFORTS.map((e) => (
              <option key={e} value={e}>
                {e}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className={f.button}
          disabled={pending || full || text.trim() === '' || info.data === undefined}
          onClick={send}
        >
          {history.length === 0 ? 'Translate' : 'Send correction'}
        </button>
        {history.length > 0 && (
          <button
            type="button"
            className={f.button}
            disabled={pending}
            onClick={() => {
              setHistory([]);
              setResult(null);
              setError(null);
            }}
          >
            Start over
          </button>
        )}
      </div>
      {full && <p className={f.note}>This conversation is long: start over to go on.</p>}
      {info.isError && (
        <p className={styles.error} role="alert">
          {errorText(info.error)}{' '}
          <button
            type="button"
            className={f.button}
            onClick={() => {
              void info.refetch();
            }}
          >
            Retry
          </button>
        </p>
      )}
      {pending && (
        <p className={f.note} role="status">
          Claude is reading the strategy…
        </p>
      )}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {result !== null && (
        <AssistantAnswer
          key={history.length}
          result={result}
          modelLabel={label ?? result.usage.model}
          onUse={onUse}
        />
      )}
    </div>
  );
}
