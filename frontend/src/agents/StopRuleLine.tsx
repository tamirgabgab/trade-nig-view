import { useState } from 'react';

import type { Account } from '../api/accounts.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { ConfirmDialog } from '../components/ConfirmDialog.tsx';
import { format } from '../components/formatNumber.ts';
import research from '../research/Research.module.css';
import styles from './Agents.module.css';
import { STOP_RULE_TEXT } from './StopRuleField.tsx';

/** A running account's stop rule (BT4, ADR 0264): since when, and how far it is from its first
 *  check; none: the button that adds it from today, for good. */
export function StopRuleLine({
  account: { name, stop_rule: rule },
  busy,
  onAdd,
}: {
  account: Account;
  busy: boolean;
  onAdd: () => void;
}) {
  const [asking, setAsking] = useState(false);
  if (rule !== null) {
    const count = (n: number) => format(n, 'count');
    return (
      <p className={research.note}>
        Stop rule{rule.added ? ', added' : ''} {formatDay(rule.since.slice(0, 10))}: below its band,
        it is paused.{' '}
        {rule.sessions < rule.need
          ? `Checked from ${count(rule.need)} sessions on; it has ${count(rule.sessions)}.`
          : 'Checked at each session’s end.'}
      </p>
    );
  }
  return (
    <div className={styles.actions}>
      <span className={styles.muted}>No stop rule.</span>
      <Button
        size="sm"
        disabled={busy}
        title="Pause it when its record falls below its band"
        onClick={() => {
          setAsking(true);
        }}
      >
        Add the stop rule
      </Button>
      {asking && (
        <ConfirmDialog
          title="Add the stop rule"
          message={`From today, “${name}” is paused when its record falls below its expected band. ${STOP_RULE_TEXT}`}
          confirmLabel="Add the stop rule"
          onConfirm={() => {
            setAsking(false);
            onAdd();
          }}
          onCancel={() => {
            setAsking(false);
          }}
        />
      )}
    </div>
  );
}
