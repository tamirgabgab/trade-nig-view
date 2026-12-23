import { Trash2 } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import { errorText } from '../api/client.ts';
import { useDeleteGoal, useLedgerGoals, useSaveGoal, type LedgerGoal } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { format, formatFraction, plural } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import planner from '../planner/Planner.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { GoalDialog } from './GoalDialog.tsx';
import { GoalPath } from './GoalPath.tsx';
import { goalIn, money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { useEmployerKey } from './useEmployer.ts';

const ils = (v: number | null) => money(v, 'ILS');

/** What a goal's odds stand on: how long a past, and how many separate spans of its length. */
function Past({ goal }: { goal: LedgerGoal }) {
  const { outlook } = goal;
  if (outlook === null) return null;
  const { months, past, first } = outlook;
  return (
    <p className={styles.note}>
      From {plural(past, 'month')} since {formatDay(first)}, in which today’s mix grew{' '}
      {formatFraction(outlook.real)} a year above prices.{' '}
      {months > 0 &&
        (past < months
          ? `That is less than the ${plural(months, 'month')} to the goal: the odds are a sketch.`
          : `That is only ${format(past / months, 'ratio')} separate spans as long as the way to the goal, so the odds are rough.`)}
    </p>
  );
}

function Goal({
  goal,
  settings,
  onEdit,
}: {
  goal: LedgerGoal;
  settings: readonly unknown[];
  onEdit: () => void;
}) {
  const [way, setWay] = useState(false);
  const wanted = useSettingsStore((s) => s.portfolio.goal_odds_pct);
  const save = useSaveGoal();
  const remove = useDeleteGoal();
  const failed = {
    onError: (e: Error) => {
      useUiStore.getState().showError(errorText(e));
    },
  };
  const { outlook } = goal;
  const today = goal.linked ? ', in today’s shekels' : '';
  const rows =
    outlook === null
      ? []
      : ([
          ['By history', outlook.real, outlook.history],
          ['Cautious', outlook.cautious_real, outlook.cautious],
        ] as const);
  return (
    <section className={styles.section} aria-label={goal.name}>
      <h3 className={styles.heading}>
        {goal.name}: {ils(goal.amount)} by {formatDay(goal.day)}
      </h3>
      <p>
        After tax{today}. {ils(goal.value)} serves it today
        {goal.deposit > 0 &&
          `, with ${ils(goal.deposit)} a month${goal.linked ? ' that rises with prices' : ''}`}
        .
      </p>
      {goal.reason !== null && <p className={styles.warning}>Not computed: {goal.reason}</p>}
      {goal.warnings.map((w) => (
        <p key={w} className={styles.warning}>
          {w}
        </p>
      ))}
      {rows.length > 0 && (
        <div className={styles.preview}>
          <table className={planner.table} aria-label={`Odds of ${goal.name}`}>
            <thead>
              <tr>
                <th scope="col">The average growth</th>
                {[
                  'Above prices, a year',
                  'Odds',
                  'One in ten ends below',
                  'Middle',
                  'One in ten ends above',
                  `Deposit for ${format(wanted, 'percent')} odds, a month`,
                ].map((h) => (
                  <th key={h} scope="col" className={styles.num}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(([name, real, odds]) => (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  <td className={styles.num}>{formatFraction(real)}</td>
                  <td className={styles.num}>{formatFraction(odds.reached)}</td>
                  <td className={styles.num}>{ils(odds.low)}</td>
                  <td className={styles.num}>{ils(odds.median)}</td>
                  <td className={styles.num}>{ils(odds.high)}</td>
                  <td className={styles.num}>{ils(odds.deposit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Past goal={goal} />
      {way && outlook !== null && <GoalPath goal={goal} settings={settings} />}
      <div className={styles.bar}>
        {outlook !== null && (
          <Button
            size="sm"
            aria-expanded={way}
            onClick={() => {
              setWay(!way);
            }}
          >
            {way ? 'Hide' : 'Show'} the way to {goal.name}
          </Button>
        )}
        <Button size="sm" aria-label={`Edit ${goal.name}`} onClick={onEdit}>
          Edit
        </Button>
        <IconButton
          label={`Delete ${goal.name}`}
          icon={<Trash2 size={14} />}
          onClick={() => {
            remove.mutate(goal.id, {
              ...failed,
              onSuccess: () => {
                useUiStore.getState().showToast(`Deleted ${goal.name}`, () => {
                  save.mutate({ id: null, goal: goalIn(goal) }, failed);
                });
              },
            });
          }}
        />
      </div>
    </section>
  );
}

/** The dated goals (RM10, ADR 0244): the odds of each amount by its day from the accounts that
 *  serve it, by history and with a lower mean, and the monthly deposit it needs. */
export function GoalsTab() {
  const { goal_odds_pct, goal_real_pct } = useSettingsStore((s) => s.portfolio);
  const settings = [...useEmployerKey(), goal_odds_pct, goal_real_pct];
  const { data, error } = useLedgerGoals(settings);
  const [open, setOpen] = useState<{ goal: LedgerGoal | null } | null>(null);
  return (
    <div aria-label="Goals">
      <p className={styles.note}>
        An amount you want by a day, and the odds of getting there with today’s mix of each account,
        drawn from whole years of its own past. Not advice, and Claude does not read it.
      </p>
      {error !== null && (
        <p className={styles.error} role="alert">
          {errorText(error)}
        </p>
      )}
      {data?.warnings.map((w) => (
        <p key={w} className={styles.warning}>
          {w}
        </p>
      ))}
      {data?.goals.map((g) => (
        <Goal
          key={g.id}
          goal={g}
          settings={settings}
          onEdit={() => {
            setOpen({ goal: g });
          }}
        />
      ))}
      {data !== undefined && (
        <>
          {data.goals.length === 0 && <p className={styles.note}>No goals yet.</p>}
          <div className={styles.bar}>
            <Button
              size="sm"
              onClick={() => {
                setOpen({ goal: null });
              }}
            >
              Add a goal
            </Button>
            <Button
              size="sm"
              onClick={() => {
                useUiStore.getState().openSettingsSection('portfolio');
              }}
            >
              Change goal settings
            </Button>
          </div>
          {data.goals.length > 0 && (
            <p className={styles.note}>
              On the goal’s day all of it is sold and the gains are taxed by Settings › Tax
              {data.income_known
                ? ', with the surtax'
                : ', with no surtax: no yearly income is typed'}
              . Not counted: the tax of going back to today’s mix every month, the tax on dividends,
              the fee of selling, and interest on shekel cash.
            </p>
          )}
        </>
      )}
      {open !== null &&
        data !== undefined &&
        createPortal(
          <GoalDialog
            goal={open.goal}
            accounts={data.accounts}
            employer={data.employer}
            onClose={() => {
              setOpen(null);
            }}
          />,
          document.body,
        )}
    </div>
  );
}
