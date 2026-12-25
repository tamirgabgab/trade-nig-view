import { useRef, useState } from 'react';

import { useAccountActions } from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import type { TrendRow } from '../api/trendPortfolio.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { CUTS_RISK_NOTE, type ModelRole } from '../components/modelRole.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { NumberField } from '../components/NumberField.tsx';
import { passportWarnings, unseen } from '../components/passportText.ts';
import research from '../research/Research.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Agents.module.css';
import { PassportWarning } from './PassportWarning.tsx';
import { StopRuleField } from './StopRuleField.tsx';

/**
 * Opens a paper account on a row of the Portfolio board (BT4, ADR 0264), as its last run left it:
 * a name, the shekels and the stop rule. Any row may be tried on paper; what its evidence lacks
 * (it does not do its role, its robustness) is told and ticked first. Opened, it shows in Agents.
 */
export function StartTrendDialog({
  row,
  role,
  onClose,
}: {
  row: TrendRow;
  role: ModelRole;
  onClose: () => void;
}) {
  const [short = row.name] = row.name.split(':');
  const actions = useAccountActions();
  const [name, setName] = useState(`Trend portfolio, ${short}`);
  const usual = useSettingsStore((s) => s.agents.account_capital);
  const [typed, setCapital] = useState<number | null>(null);
  const [stopRule, setStopRule] = useState(true);
  const [seen, setSeen] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const first = useRef<HTMLInputElement>(null);
  const fails = role === 'beat' ? 'beat holding the same assets' : 'cut risk against holding them';
  const onHoldout = row.holdout?.passes; // the top row only; undefined: not run there
  const warnings = [
    ...(row.passes ? [] : [`${short}: out of sample it does not ${fails}.`]),
    ...(onHoldout === false ? [`${short}: on the holdout it does not ${fails}.`] : []),
    ...passportWarnings([{ name: short, passport: row.passport ?? null }]),
  ];
  const blocked = name.trim() === '' ? 'Name the account.' : unseen(warnings, seen);
  const start = () => {
    setBusy(true);
    setError(null);
    actions
      .startTrend({
        name: name.trim(),
        way: row.way,
        capital: typed ?? usual,
        stop_below_band: stopRule,
      })
      .then(
        (account) => {
          onClose();
          useUiStore.getState().openRow({ place: 'account', id: account.id, row: null });
        },
        (e: unknown) => {
          setBusy(false);
          setError(errorText(e));
        },
      );
  };
  return (
    <ModalShell
      title={`Open a paper account: ${short}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-agents#a-trend-portfolio"
      className={confirm.confirm}
    >
      <form
        className={styles.form}
        noValidate // the amount steps by 1,000 from 1; NumberField checks it
        onSubmit={(e) => {
          e.preventDefault();
          start();
        }}
      >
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
        <NumberField
          label="Amount ₪"
          text="Amount"
          unit="₪"
          kind="money"
          value={typed ?? usual}
          above={1}
          max={1e12}
          step={1000}
          onCommit={setCapital}
        />
        <StopRuleField on={stopRule} onChange={setStopRule} />
        {role === 'risk' && row.passes && onHoldout !== false && (
          <p className={styles.muted}>{CUTS_RISK_NOTE}</p>
        )}
        <PassportWarning warnings={warnings} seen={seen} onSeen={setSeen} />
        <p className={styles.muted}>
          It buys its shares at the next session’s open, parts of a unit too, and trades again only
          at its own rebalances. It has no limits. The shekels become dollars once, at the Bank of
          Israel’s rate before the start.
        </p>
        {error !== null && (
          <p className={research.error} role="alert">
            {error}
          </p>
        )}
        <div className={styles.formActions}>
          <Button
            variant="primary"
            type="submit"
            disabled={busy || blocked !== null}
            aria-describedby={blocked === null ? undefined : 'start-trend-blocked'}
          >
            Open the account
          </Button>
          <Button onClick={onClose}>Cancel</Button>
        </div>
        {blocked !== null && (
          <p id="start-trend-blocked" className={styles.muted}>
            {blocked}
          </p>
        )}
        <p className={styles.muted}>Paper only: no order leaves ChartLab.</p>
      </form>
    </ModalShell>
  );
}
