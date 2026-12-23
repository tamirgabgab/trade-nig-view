import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { useSaveGoal, type LedgerGoal, type LedgerGoals } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import confirm from '../components/ConfirmDialog.module.css';
import { DateField } from '../components/DateField.tsx';
import panel from '../components/ForecastPanel.module.css';
import { localToday } from '../components/lessonsView.ts';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

/** Adds a dated goal, or corrects one (RM10, ADR 0244). */
export function GoalDialog({
  goal,
  accounts,
  employer: shares,
  onClose,
}: {
  goal: LedgerGoal | null;
  accounts: LedgerGoals['accounts'];
  /** The employer's vested shares, in shekels. */
  employer: number;
  onClose: () => void;
}) {
  const [name, setName] = useState(goal?.name ?? '');
  const [day, setDay] = useState(goal?.day ?? '');
  const [amount, setAmount] = useState(goal === null ? '' : String(goal.amount));
  const [linked, setLinked] = useState(goal?.linked ?? true);
  const [chosen, setChosen] = useState(goal?.accounts ?? []);
  const [employer, setEmployer] = useState(goal?.employer ?? false);
  // Until it is typed it follows the accounts: what went into them a month, the last year.
  const [typed, setTyped] = useState(goal === null ? null : String(goal.deposit));
  const usual = Math.round(
    accounts.filter((a) => chosen.includes(a.id)).reduce((sum, a) => sum + a.monthly, 0),
  );
  const deposit = typed ?? String(usual);
  const [tomorrow] = useState(() => localToday(new Date(Date.now() + 86_400_000)));
  const save = useSaveGoal();
  const first = useRef<HTMLInputElement>(null);
  return (
    <ModalShell
      title={goal === null ? 'Add a goal' : `Edit ${goal.name}`}
      onClose={onClose}
      initialFocus={first}
      guide="guide-portfolio#goals"
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(
            {
              id: goal?.id ?? null,
              goal: {
                name: name.trim(),
                day,
                amount: Number(amount),
                linked,
                deposit: Number(deposit),
                accounts: chosen,
                employer,
              },
            },
            { onSuccess: onClose },
          );
        }}
      >
        <label className={styles.field}>
          Name
          <input
            ref={first}
            className={shell.input}
            value={name}
            maxLength={60}
            required
            onChange={(e) => {
              setName(e.target.value);
            }}
          />
        </label>
        <div className={styles.field}>
          <span>By</span>
          <DateField label="By" value={day} min={tomorrow} onChange={setDay} />
        </div>
        <label className={styles.field}>
          Amount after tax (₪)
          <input
            className={shell.input}
            type="number"
            min={0}
            step="any"
            required
            value={amount}
            onChange={(e) => {
              setAmount(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Deposit a month (₪)
          <input
            className={shell.input}
            type="number"
            min={0}
            step="any"
            required
            value={deposit}
            onChange={(e) => {
              setTyped(e.target.value);
            }}
          />
        </label>
        <label className={`${panel.check} ${styles.wide}`}>
          <input
            type="checkbox"
            checked={linked}
            onChange={(e) => {
              setLinked(e.target.checked);
            }}
          />
          In today’s shekels: the amount and the deposit rise with prices
        </label>
        <div role="group" aria-label="What serves it" className={styles.wide}>
          <span className={styles.note}>What serves it</span>
          {accounts.map((a) => (
            <label key={a.id} className={panel.check}>
              <input
                type="checkbox"
                checked={chosen.includes(a.id)}
                onChange={(e) => {
                  setChosen(
                    e.target.checked ? [...chosen, a.id] : chosen.filter((id) => id !== a.id),
                  );
                }}
              />
              {a.name} ({money(a.value, 'ILS')})
            </label>
          ))}
          {(shares > 0 || employer) && (
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={employer}
                onChange={(e) => {
                  setEmployer(e.target.checked);
                }}
              />
              Employer’s shares, vested ({money(shares, 'ILS')})
            </label>
          )}
        </div>
        <p className={`${styles.note} ${styles.wide}`}>
          The deposit is split between the accounts by what each holds today. It starts as the last
          12 months’ average into them.
        </p>
        {save.error !== null && (
          <p className={`${styles.error} ${styles.wide}`} role="alert">
            {errorText(save.error)}
          </p>
        )}
        <div className={`${confirm.actions} ${styles.wide}`}>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={
              save.isPending ||
              name.trim() === '' ||
              day === '' ||
              !(Number(amount) > 0) ||
              (chosen.length === 0 && !employer)
            }
          >
            Save goal
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
