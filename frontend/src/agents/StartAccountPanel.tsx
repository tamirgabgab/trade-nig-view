import { X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import {
  useAccountActions,
  useAccountModels,
  type Account,
  type Limits,
  type Side,
} from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import type { ProfileId } from '../api/strategies.ts';
import { IconButton } from '../components/IconButton.tsx';
import { CUTS_RISK_NOTE, cutsRisk } from '../components/modelRole.ts';
import { NumberField } from '../components/NumberField.tsx';
import { passportWarnings, unseen } from '../components/passportText.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { AGENTS_DEFAULTS, DEFAULT_LIMITS } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { AgentDefaultButtons } from './AgentDefaultButtons.tsx';
import { LimitsFields } from './LimitsFields.tsx';
import { PassportWarning } from './PassportWarning.tsx';
import { StopRuleField } from './StopRuleField.tsx';
import { Button } from '../components/Button.tsx';
import { useEscape } from '../components/useEscape.ts';
import { heldBy } from '../components/useHeldSubmit.ts';

const SIDES: readonly [Side, string][] = [
  ['long', 'Long only'],
  ['short', 'Short only'],
  ['both', 'Long and short'],
];

/**
 * "Start an account" (AG2): a side, a saved model of that side (its newest by default), the
 * shekels and its limits (AG4: the profile's by default); a model that does not do what its role
 * asks (BT1) cannot be chosen, and one that cuts risk says so; one whose robustness was not
 * checked or failed a test starts after its warning is ticked (BT3). The account starts flat at the
 * next session: its first entry is a new signal.
 */
export function StartAccountPanel({
  profile,
  label,
  model: wanted = null,
  taken = false,
  onStarted,
  onClose,
}: {
  profile: ProfileId;
  label: string;
  /** The model to start on (a saved model's Start an account, UX6); null: the newest. */
  model?: string | null;
  /** The profile has a live account: one at a time. */
  taken?: boolean;
  onStarted: (account: Account) => void;
  onClose: () => void;
}) {
  const models = useAccountModels(profile);
  const actions = useAccountActions();
  const [chosen, setSide] = useState<Side | null>(null);
  const [picked, setPicked] = useState<string | null>(wanted);
  // Settings › Agents' (DEF7) until one is typed.
  const agents = useSettingsStore((s) => s.agents);
  const [typed, setCapital] = useState<number | null>(null);
  const capital = typed ?? agents.account_capital;
  const defaults = agents.limits[profile];
  const [edited, setLimits] = useState<Limits | null>(null);
  const limits = edited ?? defaults;
  const [stopRule, setStopRule] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => {
    first.current?.focus();
  }, []);
  useEscape(onClose, 'agents');
  // The asked model's side, else the newest model's, until one is chosen.
  const side =
    chosen ??
    models.data?.find((m) => m.name === wanted && m.edge)?.side ??
    models.data?.find((m) => m.edge)?.side ??
    'long';
  const mine = (models.data ?? []).filter((m) => m.side === side);
  const model = mine.find((m) => m.name === picked) ?? mine.find((m) => m.edge) ?? null;

  // Its robustness (BT3): not checked, or a test failed, is told and ticked before a start.
  const warnings = passportWarnings(model === null ? [] : [model]);
  const [seen, setSeen] = useState('');
  // Why it cannot start (UX6): beside the disabled button, before the click.
  const blocked = taken
    ? `The ${label} profile has its account: retire it first.`
    : model === null
      ? `No ${label} model of this side beats buy-and-hold or cuts risk: save one from its leaderboard.`
      : unseen(warnings, seen);
  const start = () => {
    if (model === null) return;
    setBusy(true);
    setError(null);
    actions
      .start({ profile, model: model.name, capital, limits, stop_below_band: stopRule })
      .then(onStarted, (e: unknown) => {
        setError(errorText(e));
        setBusy(false);
      });
  };

  return (
    <aside className={styles.panel} aria-labelledby="start-account-title">
      <header className={styles.panelHead}>
        <h2 id="start-account-title">Start the {label} account</h2>
        <IconButton
          label="Close"
          tooltip="Close without starting"
          icon={<X size={16} />}
          onClick={onClose}
        />
      </header>
      <div className={styles.form}>
        <fieldset className={styles.formField}>
          <legend>Side</legend>
          {SIDES.map(([id, name], i) => (
            <label key={id}>
              <input
                ref={i === 0 ? first : undefined}
                type="radio"
                name="account-side"
                checked={side === id}
                onChange={() => {
                  setSide(id);
                  setPicked(null);
                }}
              />{' '}
              {name}
            </label>
          ))}
        </fieldset>
        <label className={styles.formField}>
          Model
          <select
            value={model?.name ?? ''}
            disabled={mine.length === 0}
            onChange={(e) => {
              setPicked(e.target.value);
            }}
          >
            {mine.length === 0 && <option value="">None saved of this side</option>}
            {mine.map((m) => (
              <option key={m.name} value={m.name} disabled={!m.edge}>
                {m.name}
              </option>
            ))}
          </select>
        </label>
        {cutsRisk(model?.name) && <p className={styles.muted}>{CUTS_RISK_NOTE}</p>}
        <PassportWarning warnings={warnings} seen={seen} onSeen={setSeen} />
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
        <LimitsFields value={limits} defaults={defaults} onChange={setLimits} />
        <StopRuleField on={stopRule} onChange={setStopRule} />
        <AgentDefaultButtons
          values={{ account_capital: capital, limits: { ...agents.limits, [profile]: limits } }}
          defaults={{
            account_capital: AGENTS_DEFAULTS.account_capital,
            limits: { ...agents.limits, [profile]: DEFAULT_LIMITS[profile] },
          }}
          onFollow={() => {
            setCapital(null);
            setLimits(null);
          }}
        />
        <p className={styles.muted}>
          It starts flat at the next session and trades every symbol of the model at an equal share.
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
            disabled={busy || blocked !== null}
            title={blocked ?? undefined}
            aria-describedby={blocked === null ? undefined : 'start-account-blocked'}
            onClick={(e) => {
              if (!heldBy(e.currentTarget.closest('aside'))) start();
            }}
          >
            Start the account
          </Button>
          <Button onClick={onClose}>Cancel</Button>
        </div>
        {blocked !== null && (
          <p id="start-account-blocked" className={styles.muted}>
            {blocked}
          </p>
        )}
        <p className={styles.muted}>Paper only: no order leaves ChartLab.</p>
      </div>
    </aside>
  );
}
