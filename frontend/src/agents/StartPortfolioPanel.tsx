import { X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import {
  useAccountActions,
  usePortfolioModels,
  type Account,
  type Limits,
} from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { IconButton } from '../components/IconButton.tsx';
import { NumberField } from '../components/NumberField.tsx';
import { passportWarnings, unseen } from '../components/passportText.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { AGENTS_DEFAULTS, strictest } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { AgentDefaultButtons } from './AgentDefaultButtons.tsx';
import { LimitsFields } from './LimitsFields.tsx';
import { PassportWarning } from './PassportWarning.tsx';
import { StopRuleField } from './StopRuleField.tsx';
import { WeightingFields, type Weighting } from './WeightingFields.tsx';
import { Button } from '../components/Button.tsx';
import { useEscape } from '../components/useEscape.ts';
import { heldBy } from '../components/useHeldSubmit.ts';

/**
 * "Start a portfolio" (AG4, ADR 0094): a name, saved models of any profiles (each beating
 * buy-and-hold), how the capital splits over them, the limits (the strictest of their profiles'
 * by default) and the shekels. It starts flat at the next session, beside the profiles' accounts.
 */
export function StartPortfolioPanel({
  onStarted,
  onClose,
}: {
  onStarted: (account: Account) => void;
  onClose: () => void;
}) {
  const models = usePortfolioModels();
  const actions = useAccountActions();
  const [name, setName] = useState('');
  useEscape(onClose, 'agents');
  const [picked, setPicked] = useState<string[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [weighting, setWeighting] = useState<Weighting>('equal');
  // Settings › Agents' (DEF7) until one is typed.
  const agents = useSettingsStore((s) => s.agents);
  const [typedTarget, setTarget] = useState<number | null>(null);
  const target = typedTarget ?? agents.target_volatility_pct;
  const [typed, setCapital] = useState<number | null>(null);
  const capital = typed ?? agents.account_capital;
  const [stopRule, setStopRule] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  const chosen = models.filter((m) => picked.includes(m.name));
  const profiles = [...new Set(chosen.map((m) => m.profile))];
  const defaults = profiles.length > 0 ? strictest(agents.limits, profiles) : undefined;
  const [edited, setLimits] = useState<Limits | null>(null);
  const limits = edited ?? defaults ?? null;
  // Fixed weights: each model's, an equal share until one is typed.
  const weight = (model: string) => weights[model] ?? Math.floor(100 / Math.max(picked.length, 1));

  // Their robustness (BT3): as in Start an account.
  const warnings = passportWarnings(chosen);
  const [seen, setSeen] = useState('');

  const start = () => {
    const missing =
      name.trim() === ''
        ? 'Name the portfolio.'
        : chosen.length === 0
          ? 'Choose one model at least.'
          : unseen(warnings, seen);
    if (missing !== null) {
      setError(missing);
      return;
    }
    setBusy(true);
    setError(null);
    actions
      .startPortfolio({
        name: name.trim(),
        models: chosen.map((m) => ({
          profile: m.profile,
          model: m.name,
          weight: weighting === 'fixed' ? weight(m.name) : null,
        })),
        capital,
        weighting,
        // only risk parity reads it: another weighting keeps the app's (and its hash)
        target_volatility_pct:
          weighting === 'risk_parity' ? target : AGENTS_DEFAULTS.target_volatility_pct,
        limits,
        stop_below_band: stopRule,
      })
      .then(onStarted, (e: unknown) => {
        setError(errorText(e));
        setBusy(false);
      });
  };

  return (
    <aside className={styles.panel} aria-labelledby="start-portfolio-title">
      <header className={styles.panelHead}>
        <h2 id="start-portfolio-title">Start a portfolio</h2>
        <IconButton
          label="Close"
          tooltip="Close without starting"
          icon={<X size={16} />}
          onClick={onClose}
        />
      </header>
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
        <fieldset className={styles.formField}>
          <legend>Models</legend>
          {models.length === 0 && (
            <p className={styles.muted}>No saved model yet: save one from a leaderboard.</p>
          )}
          {models.map((m) => (
            <div key={m.name} className={styles.limit}>
              <label>
                <input
                  type="checkbox"
                  checked={picked.includes(m.name)}
                  disabled={!m.edge}
                  onChange={(e) => {
                    setPicked(
                      e.target.checked ? [...picked, m.name] : picked.filter((n) => n !== m.name),
                    );
                    setLimits(null); // the defaults are the strictest of the models' profiles
                  }}
                />{' '}
                {m.name}
              </label>
              {weighting === 'fixed' && picked.includes(m.name) && (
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
            </div>
          ))}
        </fieldset>
        <PassportWarning warnings={warnings} seen={seen} onSeen={setSeen} />
        <WeightingFields
          name="portfolio-weighting"
          weighting={weighting}
          target={target}
          onWeighting={setWeighting}
          onTarget={setTarget}
        />
        {limits !== null && (
          <LimitsFields value={limits} defaults={defaults} onChange={setLimits} />
        )}
        <StopRuleField on={stopRule} onChange={setStopRule} />
        <NumberField
          label="Amount ₪"
          text="Amount"
          unit="₪"
          kind="money"
          value={capital}
          above={1}
          max={1e12}
          step={1000}
          onCommit={setCapital}
        />
        <AgentDefaultButtons
          values={{ account_capital: capital, target_volatility_pct: target }}
          defaults={{
            account_capital: AGENTS_DEFAULTS.account_capital,
            target_volatility_pct: AGENTS_DEFAULTS.target_volatility_pct,
          }}
          onFollow={() => {
            setCapital(null);
            setTarget(null);
          }}
        />
        <p className={styles.muted}>
          It starts flat at the next session and trades every symbol of its models on one capital.
          The shekels become dollars once, at the Bank of Israel’s rate before the start.
        </p>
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
              if (!heldBy(e.currentTarget.closest('aside'))) start();
            }}
          >
            Start the portfolio
          </Button>
          <Button onClick={onClose}>Cancel</Button>
        </div>
        <p className={styles.muted}>Paper only: no order leaves ChartLab.</p>
      </div>
    </aside>
  );
}
