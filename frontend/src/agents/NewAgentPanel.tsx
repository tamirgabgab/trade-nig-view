import { X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { createAgent, fetchModel, type Agent } from '../api/agents.ts';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import { errorText } from '../api/client.ts';
import { useStrategyCatalog, type ProfileId } from '../api/strategies.ts';
import { DateField } from '../components/DateField.tsx';
import { IconButton } from '../components/IconButton.tsx';
import { NumberField } from '../components/NumberField.tsx';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';

type Mode = 'replay' | 'forward';

/** Today as 'YYYY-MM-DD' (the user's day). */
const today = () => new Date().toLocaleDateString('en-CA');

/**
 * "New paper agent" (AG1b): a right-hand panel beside the agents. One saved model on the
 * symbols it was validated on, a capital, a start, and a replay to an end or forward to now.
 */
export function NewAgentPanel({
  onCreated,
  onClose,
}: {
  onCreated: (agent: Agent) => void;
  onClose: () => void;
}) {
  const saved = useStrategyCatalog().data?.saved ?? [];
  const [name, setName] = useState('');
  const [model, setModel] = useState('');
  const [symbols, setSymbols] = useState<string[] | null>(null);
  const [capital, setCapital] = useState(DEFAULT_COSTS.capital);
  const [start, setStart] = useState('');
  const [mode, setMode] = useState<Mode>('replay');
  const [end, setEnd] = useState(today);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  const chosen = useRef('');
  useEffect(() => {
    first.current?.focus();
  }, []);

  const pick = (picked: string) => {
    setModel(picked);
    setSymbols(null);
    if (picked === '') return;
    chosen.current = picked;
    // Only the chosen model's answer: a slower one for a model left since is dropped.
    fetchModel(picked).then(
      (m) => {
        if (chosen.current === picked) setSymbols(m?.symbols ?? []);
      },
      (e: unknown) => {
        if (chosen.current === picked) setError(errorText(e));
      },
    );
  };
  const profile = saved.find((s) => s.name === model)?.profile as ProfileId | undefined;
  const missing =
    name.trim() === ''
      ? 'Name the agent.'
      : model === ''
        ? 'Choose a saved model.'
        : symbols === null || profile === undefined
          ? 'Reading the model’s symbols: try again in a moment.'
          : symbols.length === 0
            ? 'This strategy has no validated symbols: choose a model saved from a leaderboard.'
            : start === ''
              ? 'Choose its first day.'
              : mode === 'replay' && end < start
                ? 'A replay ends on or after its start.'
                : null;

  const submit = () => {
    if (missing !== null || symbols === null || profile === undefined) {
      setError(missing);
      return;
    }
    setBusy(true);
    setError(null);
    createAgent(name.trim(), {
      profile,
      strategies: [{ strategy: model, symbols }],
      currency: 'USD',
      settings: { ...DEFAULT_COSTS, capital },
      start,
      mode,
      end: mode === 'replay' ? end : null,
    }).then(onCreated, (err: unknown) => {
      setError(errorText(err));
      setBusy(false);
    });
  };

  return (
    <aside className={styles.panel} aria-labelledby="new-agent-title">
      <header className={styles.panelHead}>
        <h2 id="new-agent-title">New paper agent</h2>
        <IconButton
          label="Close"
          tooltip="Close the new agent"
          icon={<X size={16} />}
          onClick={onClose}
        />
      </header>
      {/* Not a <form>: Enter commits a date field, it does not create the agent. */}
      <div className={styles.form}>
        <label className={styles.formField}>
          Name
          <input
            ref={first}
            className={research.choice}
            value={name}
            maxLength={80}
            onChange={(e) => {
              setName(e.target.value);
            }}
          />
        </label>
        <label className={styles.formField}>
          Model
          <select
            className={research.choice}
            value={model}
            onChange={(e) => {
              pick(e.target.value);
            }}
          >
            <option value="">Choose a saved model</option>
            {saved.map((s) => (
              <option key={s.name} value={s.name}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        {symbols !== null && symbols.length > 0 && (
          <p className={styles.muted}>
            Its symbols ({symbols.length}): {symbols.join(', ')}
          </p>
        )}
        <NumberField
          label="Capital"
          value={capital}
          min={0}
          max={1e12}
          step={1000}
          onCommit={setCapital}
        />
        <DateField label="Start" value={start} onChange={setStart} max={today()} />
        <fieldset className={styles.formField}>
          <legend>Run</legend>
          <label>
            <input
              type="radio"
              name="agent-mode"
              checked={mode === 'replay'}
              onChange={() => {
                setMode('replay');
              }}
            />{' '}
            Replay a window of the past
          </label>
          <label>
            <input
              type="radio"
              name="agent-mode"
              checked={mode === 'forward'}
              onChange={() => {
                setMode('forward');
              }}
            />{' '}
            Forward, to the last closed bar
          </label>
        </fieldset>
        {mode === 'replay' && (
          <DateField label="End" value={end} onChange={setEnd} min={start || undefined} />
        )}
        {error !== null && (
          <p className={research.error} role="alert">
            {error}
          </p>
        )}
        <div className={styles.formActions}>
          <button type="button" className={styles.primary} disabled={busy} onClick={submit}>
            Create the agent
          </button>
          <button type="button" className={styles.button} onClick={onClose}>
            Cancel
          </button>
        </div>
        <p className={styles.muted}>Paper only: no order leaves ChartLab.</p>
      </div>
    </aside>
  );
}
