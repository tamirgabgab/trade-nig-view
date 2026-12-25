import { Trash2, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import type { Limits } from '../api/accounts.ts';
import { createAgent, fetchModel, type Agent } from '../api/agents.ts';
import { DEFAULT_COSTS } from '../api/backtest.ts';
import { AGENTS_DEFAULTS, strictest } from '../store/agentSettings.ts';
import { formCosts, interestOf } from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { errorText } from '../api/client.ts';
import { useStrategyCatalog, type ProfileId } from '../api/strategies.ts';
import { DateField } from '../components/DateField.tsx';
import { IconButton } from '../components/IconButton.tsx';
import { NumberField } from '../components/NumberField.tsx';
import { symbolName } from '../components/symbolName.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { AgentDefaultButtons } from './AgentDefaultButtons.tsx';
import { LimitsFields } from './LimitsFields.tsx';
import { WeightingFields, type Weighting } from './WeightingFields.tsx';
import { Button } from '../components/Button.tsx';
import { useEscape } from '../components/useEscape.ts';
import { heldBy } from '../components/useHeldSubmit.ts';

type Mode = 'replay' | 'forward';
/** A chosen model: its profile, and its symbols once read (null: reading). */
type Chosen = { name: string; profile: ProfileId; symbols: string[] | null };
/** The quickest first: an agent of several profiles runs on the quickest's cursor. */
const QUICKEST: readonly ProfileId[] = ['day', 'swing', 'position', 'long_term'];

/** Today as 'YYYY-MM-DD' (the user's day). */
const today = () => new Date().toLocaleDateString('en-CA');

/**
 * "New paper agent" (AG1b): a right-hand panel beside the agents. Saved models on the symbols
 * each was validated on (several, AG4: how the capital splits over them, and limits if wanted), a
 * capital, a start, and a replay to an end or forward to now.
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
  useEscape(onClose, 'agents');
  const [models, setModels] = useState<Chosen[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [weighting, setWeighting] = useState<Weighting>('equal');
  // Settings › Agents' (DEF7) until one is typed.
  const agents = useSettingsStore((s) => s.agents);
  const [typedTarget, setTarget] = useState<number | null>(null);
  const target = typedTarget ?? agents.target_volatility_pct;
  const [limited, setLimited] = useState(false);
  const [edited, setLimits] = useState<Limits | null>(null);
  // The form opens with Settings › Backtests' costs (DEF6).
  const [costs] = useState(() => formCosts(useSettingsStore.getState().backtests, false));
  const [capital, setCapital] = useState(costs.capital);
  const [start, setStart] = useState('');
  const [mode, setMode] = useState<Mode>('replay');
  const [end, setEnd] = useState(today);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  const profiles = [...new Set(models.map((m) => m.profile))];
  const defaults = limited && profiles.length > 0 ? strictest(agents.limits, profiles) : undefined;
  const limits = edited ?? defaults ?? null;
  // Fixed weights: each model's, an equal share until one is typed.
  const weight = (model: string) => weights[model] ?? Math.floor(100 / Math.max(models.length, 1));
  // One model: its weights are not shown, so it is sized equally whatever was chosen with more.
  const how = models.length > 1 ? weighting : 'equal';

  const add = (picked: string) => {
    const profile = saved.find((s) => s.name === picked)?.profile as ProfileId | undefined;
    if (picked === '' || profile === undefined || models.some((m) => m.name === picked)) return;
    setModels([...models, { name: picked, profile, symbols: null }]);
    setLimits(null); // the defaults are the models' profiles'
    // Its answer lands on it if it is still chosen.
    fetchModel(picked).then(
      (m) => {
        setModels((now) =>
          now.map((c) => (c.name === picked ? { ...c, symbols: m?.symbols ?? [] } : c)),
        );
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  const profile = QUICKEST.find((p) => profiles.includes(p));
  const missing =
    name.trim() === ''
      ? 'Name the agent.'
      : models.length === 0 || profile === undefined
        ? 'Choose a saved model.'
        : models.some((m) => m.symbols === null)
          ? 'Reading the model’s symbols: try again in a moment.'
          : models.some((m) => m.symbols?.length === 0)
            ? 'This strategy has no validated symbols: choose a model saved from a leaderboard.'
            : start === ''
              ? 'Choose its first day.'
              : mode === 'replay' && end < start
                ? 'A replay ends on or after its start.'
                : null;

  const submit = () => {
    if (missing !== null || profile === undefined) {
      setError(missing);
      return;
    }
    setBusy(true);
    setError(null);
    createAgent(name.trim(), {
      profile,
      strategies: models.map((m) => ({
        strategy: m.name,
        symbols: m.symbols ?? [],
        weight: how === 'fixed' ? weight(m.name) : null,
      })),
      currency: 'USD',
      settings: {
        ...DEFAULT_COSTS,
        ...costs,
        capital,
        calc: interestOf(useSettingsStore.getState().calculations), // as an account's (BT1)
      },
      start,
      mode,
      end: mode === 'replay' ? end : null,
      weighting: how,
      // only risk parity reads it: another weighting keeps the app's (and its hash)
      target_volatility_pct: how === 'risk_parity' ? target : AGENTS_DEFAULTS.target_volatility_pct,
      limits: limited ? limits : null,
      stop_below_band: false, // a live account's (BT4)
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
            value=""
            onChange={(e) => {
              add(e.target.value);
            }}
          >
            <option value="">{models.length === 0 ? 'Choose a saved model' : 'Add a model'}</option>
            {saved.map((s) => (
              <option key={s.name} value={s.name} disabled={models.some((m) => m.name === s.name)}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        {models.length > 0 && (
          <ul className={styles.models} aria-label="Models">
            {models.map((m) => (
              <li key={m.name}>
                <div className={styles.limit}>
                  <strong>{m.name}</strong>
                  <IconButton
                    label={`Remove ${m.name}`}
                    tooltip="Remove this model"
                    icon={<Trash2 size={14} />}
                    onClick={() => {
                      setModels(models.filter((c) => c.name !== m.name));
                      setLimits(null);
                    }}
                  />
                </div>
                {m.symbols !== null && m.symbols.length > 0 && (
                  <p className={styles.muted}>
                    Its symbols ({m.symbols.length}): {m.symbols.map(symbolName).join(', ')}
                  </p>
                )}
                {how === 'fixed' && (
                  <NumberField
                    label={`Weight of ${m.name} %`}
                    text={`Weight of ${m.name}`}
                    unit="%"
                    value={weight(m.name)}
                    above={0}
                    max={100}
                    step={5}
                    onCommit={(v) => {
                      setWeights({ ...weights, [m.name]: v });
                    }}
                  />
                )}
              </li>
            ))}
          </ul>
        )}
        {models.length > 1 && (
          <WeightingFields
            name="agent-weighting"
            weighting={weighting}
            target={target}
            onWeighting={setWeighting}
            onTarget={setTarget}
          />
        )}
        {models.length > 1 && (
          <AgentDefaultButtons
            values={{ target_volatility_pct: target }}
            defaults={{ target_volatility_pct: AGENTS_DEFAULTS.target_volatility_pct }}
            onFollow={() => {
              setTarget(null);
            }}
          />
        )}
        <NumberField
          label="Capital"
          kind="money"
          unit="$"
          value={capital}
          above={0}
          max={1e12}
          step={1000}
          onCommit={setCapital}
        />
        <label className={styles.limit}>
          <input
            type="checkbox"
            checked={limited}
            onChange={(e) => {
              setLimited(e.target.checked);
            }}
          />
          Use limits
        </label>
        {limited && limits !== null && (
          <LimitsFields value={limits} defaults={defaults} onChange={setLimits} />
        )}
        <label className={styles.formField}>
          Start
          <DateField label="Start" value={start} onChange={setStart} max={today()} />
        </label>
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
          <label className={styles.formField}>
            End
            <DateField label="End" value={end} onChange={setEnd} min={start || undefined} />
          </label>
        )}
        {error !== null && (
          <p className={research.error} role="alert">
            {error}
          </p>
        )}
        <div className={styles.formActions}>
          <Button
            variant="primary"
            disabled={busy}
            onClick={(e) => {
              if (!heldBy(e.currentTarget.closest('aside'))) submit();
            }}
          >
            Create the agent
          </Button>
          <Button onClick={onClose}>Cancel</Button>
        </div>
        <p className={styles.muted}>Paper only: no order leaves ChartLab.</p>
      </div>
    </aside>
  );
}
