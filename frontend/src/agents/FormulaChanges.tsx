import type { Account } from '../api/accounts.ts';
import { Badge } from '../components/Badge.tsx';
import { formatDay } from '../components/calendar.ts';
import { localToday } from '../components/lessonsView.ts';
import { format } from '../components/formatNumber.ts';
import styles from './Agents.module.css';

/** Beside an account's name: an indicator it reads, or the engine, has changed since it started. */
export function FormulaBadge({ account }: { account: Account }) {
  return account.changes.length > 0 && <Badge tone="warning">Formula changed</Badge>;
}

/** What changed, when, and what it means for the account (AG11, ADR 0332): it goes on. */
export function FormulaChanges({ account }: { account: Account }) {
  return account.changes.map(({ wall, moved, gone, added }) => (
    <p key={wall} className={styles.caution} role="note">
      {moved.map((m) => `${m.name} (version ${String(m.before)} → ${String(m.after)})`).join(', ')}{' '}
      changed {wall === null ? 'since its last run' : `on ${formatDay(localToday(new Date(wall)))}`}
      . The account goes on: its curve and trades are computed with the new version from its start,
      and its journal keeps what was decided before.
      {gone + added > 0 &&
        ` Of what the journal holds, the new version does not decide ${format(gone, 'count')}, and it decides ${format(added, 'count')} that the journal did not have.`}
    </p>
  ));
}
