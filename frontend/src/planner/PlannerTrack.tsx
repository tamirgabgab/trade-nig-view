import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { performanceQuery, useLedgerAccounts } from '../api/ledger.ts';
import {
  deleteTracked,
  deleteTrackedBalance,
  getTracked,
  listTracked,
  putTrackedBalance,
  trackedToday,
  TRACKED_KEY,
  type TrackedEntry,
  type TrackedPlan,
  type TrackedToday,
} from '../api/planner.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { format } from '../components/formatNumber.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Planner.module.css';
import { PlannerBandChart } from './PlannerBandChart.tsx';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerGuide } from './PlannerGuide.tsx';
import { PlannerHeading } from './PlannerHeading.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { PlannerStory } from './PlannerStory.tsx';
import { percent, plainPercent, shekels } from './plannerFormat.ts';

const SOURCES: Record<TrackedEntry['source'], string> = {
  typed: 'Typed',
  portfolio: 'My portfolio',
};

/** The month a balance is put down for at first: the last whose date has passed (1 at least). */
function monthNow(plan: TrackedPlan, today: string): number {
  const passed = plan.days.filter((day) => day <= today).length - 1;
  return Math.min(Math.max(passed, 1), plan.months);
}

/** Where the rate stands against Guardrails' two rails. */
function railWords(rate: number, [low, high]: readonly number[]): string {
  if (rate > (high ?? rate)) return 'Above the upper rail';
  if (rate < (low ?? rate)) return 'Below the lower rail';
  return 'Inside the rails';
}

/** What the rule paid in the last month put down, and what it owed when that was less. */
function paid(rule: NonNullable<TrackedToday['rule']>): PlannerCard {
  const label = 'Paid that month';
  const note = 'What the rule paid in the last month put down, net of the tax and the costs';
  return rule.due > 0 && Math.abs(rule.due - rule.net) >= 0.005
    ? [label, shekels(rule.net), note, `${shekels(rule.due)} owed`]
    : [label, shekels(rule.net), note];
}

function todayCards(today: TrackedToday): PlannerCard[] {
  const { rule } = today;
  return [
    ...(today.percentile === null
      ? []
      : ([
          [
            'Percentile today',
            format(today.percentile, 'count'),
            'Where the balance falls among the worlds the plan was saved with, that month: 50 is the median',
            `of the saved fan, ${datesIn(today.day)}`,
          ],
        ] satisfies PlannerCard[])),
    [
      'Lasted at the save',
      plainPercent(today.survival_then),
      'The share of its worlds that paid to the end',
    ],
    [
      'Lasts from today',
      plainPercent(today.survival_now),
      'The same worlds made again and joined to the actual months: the share that pays to the end',
    ],
    ['Months left', format(today.months_left, 'count')],
    ...(rule === null ? [] : [paid(rule)]),
    ...(rule?.rate == null || rule.rails == null
      ? []
      : ([
          [
            'Withdrawal rate now',
            percent(rule.rate),
            `The year's amount over the balance; the rails are ${percent(rule.rails[0])} to ${percent(rule.rails[1])}`,
            railWords(rule.rate, rule.rails),
          ],
        ] satisfies PlannerCard[])),
    ...(rule?.decides == null
      ? []
      : ([
          [
            'Next decision',
            datesIn(rule.decides),
            'The next date the rule sets its amount for the year',
          ],
        ] satisfies PlannerCard[])),
  ];
}

function todaySentence(plan: TrackedPlan, today: TrackedToday): string {
  if (today.percentile === null) {
    return `Nothing put down yet: the plan lasted in ${plainPercent(today.survival_then)} of its worlds when it was saved.`;
  }
  return (
    `On ${datesIn(today.day)}, month ${format(today.month, 'count')} of ${format(plan.months, 'count')}, ` +
    `the balance is at percentile ${format(today.percentile, 'count')} of the saved fan; from today the ` +
    `plan lasts in ${plainPercent(today.survival_now)} of its worlds, against ` +
    `${plainPercent(today.survival_then)} at the save.`
  );
}

/**
 * The Track tab (TY10, ADR 0211): a withdrawal plan saved from the Withdraw tab against the
 * balances put down month by month, typed or read from the real portfolio. Its fan as saved,
 * the balances on it, and the plan run again from the last of them.
 */
export function PlannerTrack({ hidden }: { hidden: boolean }) {
  const client = useQueryClient();
  const list = useQuery({ queryKey: TRACKED_KEY, queryFn: listTracked, enabled: !hidden });
  const plans = list.data ?? [];
  const newest = plans[0]?.name ?? null;
  const [chosen, setChosen] = useState<string | null>(null);
  const [month, setMonth] = useState<number | null>(null);
  // What is about to be saved for the month: typed, or read from the portfolio.
  const [entry, setEntry] = useState<{ balance: number; source: TrackedEntry['source'] } | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);
  /** Another plan on screen: its own month, nothing typed for it yet. */
  const pickPlan = (next: string | null) => {
    setChosen(next);
    setMonth(null);
    setEntry(null);
    setError(null);
  };
  // A plan saved since (Withdraw's Track this plan) is the one shown.
  const [seen, setSeen] = useState(newest);
  if (seen !== newest) {
    setSeen(newest);
    pickPlan(null);
  }
  const name = plans.some((p) => p.name === chosen) ? chosen : newest;
  const detail = useQuery({
    queryKey: [...TRACKED_KEY, name],
    queryFn: () => getTracked(name ?? ''),
    enabled: !hidden && name !== null,
  });
  const plan = detail.data?.name === name ? detail.data : undefined;
  const today = useQuery({
    // A plan tracked again under a deleted one's name starts at the same revision.
    queryKey: ['planner', 'tracked-today', name, plan?.saved_at, plan?.revision],
    queryFn: () => trackedToday(name ?? ''),
    enabled: !hidden && plan !== undefined,
    // Seconds for a long plan: again only when a balance changes.
    staleTime: Infinity,
    retry: false,
  });
  const accounts = useLedgerAccounts();
  const real = (accounts.data ?? []).filter((a) => a.kind !== 'model');

  const [account, setAccount] = useState('all');
  const [busy, setBusy] = useState(false);

  const at =
    plan === undefined ? 1 : (month ?? monthNow(plan, new Date().toISOString().slice(0, 10)));
  const day = plan?.days[at] ?? '';
  const saved = plan?.balances.find((b) => b.month === at);
  const pickMonth = (next: number) => {
    setMonth(next);
    setEntry(null);
    setError(null);
  };
  /** A write, then the plan and the list again; a 409 reads the plan again too. */
  const write = async (work: () => Promise<TrackedPlan | undefined>) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await work();
      if (updated !== undefined) client.setQueryData([...TRACKED_KEY, updated.name], updated);
      setEntry(null);
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
      void client.invalidateQueries({ queryKey: TRACKED_KEY, exact: true });
      void client.invalidateQueries({ queryKey: [...TRACKED_KEY, name], exact: true });
    }
  };
  const read = async () => {
    setBusy(true);
    setError(null);
    try {
      const value = await client.query({
        ...performanceQuery(account === 'all' ? null : Number(account), 'ILS', ''),
        retry: false,
      });
      // The value on the last day on or before the month's date.
      const index = value.days.findLastIndex((d) => d <= day);
      const last = value.days.at(-1);
      if (last === undefined) setError('The portfolio holds nothing yet.');
      else if (index < 0) {
        setError(datesIn(`The portfolio starts on ${value.days[0] ?? last}, after ${day}.`));
      } else if (day > last)
        setError(datesIn(`The month’s date is after the portfolio’s last day, ${last}.`));
      else
        setEntry({
          balance: Math.round((value.value[index] ?? 0) * 100) / 100,
          source: 'portfolio',
        });
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  };
  const askDelete = (doomed: TrackedPlan) => {
    useUiStore.getState().setAsk({
      title: `Delete ${doomed.name}`,
      message: `Delete the tracked plan ${doomed.name} with its saved fan and every balance put down? This cannot be undone.`,
      confirmLabel: `Delete ${doomed.name}`,
      run: () => {
        void write(async () => {
          await deleteTracked(doomed);
          pickPlan(null);
          return undefined;
        });
      },
    });
  };

  const bands = plan?.bands;
  const points =
    bands === undefined
      ? []
      : bands.p50.map((_, k) => ({
          year: k / 12,
          value: bands.p50[k] ?? 0,
          bands: [
            [bands.p5[k] ?? 0, bands.p95[k] ?? 0],
            [bands.p25[k] ?? 0, bands.p75[k] ?? 0],
          ] as const,
        }));
  const said = (b: TrackedEntry) =>
    `${datesIn(b.day)}: ${shekels(b.balance)}, percentile ${format(b.percentile, 'count')}`;

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-track"
      aria-labelledby="planner-tab-track"
      hidden={hidden}
    >
      <form
        id="planner-track"
        className={styles.form}
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          if (plan !== undefined && entry !== null) {
            void write(() => putTrackedBalance(plan, at, entry.balance, entry.source));
          }
        }}
      >
        {plans.length > 0 && name !== null && (
          <Card title="Tracked plan" className={styles.section}>
            <PlannerSelect
              label="Tracked plan"
              text="Plan"
              value={name}
              options={plans.map((p) => [p.name, p.name] as const)}
              onChange={pickPlan}
            />
            {plan !== undefined && (
              <>
                <p className={styles.note}>
                  {datesIn(
                    `Saved ${plan.saved_at.slice(0, 10)}: ${format(plan.months, 'count')} months from ${plan.start}. ` +
                      `It lasted in ${plainPercent(plan.survival)} of its worlds.`,
                  )}
                </p>
                <div className={styles.actions}>
                  <Button
                    variant="danger"
                    disabled={busy}
                    onClick={() => {
                      askDelete(plan);
                    }}
                  >
                    Delete plan
                  </Button>
                </div>
              </>
            )}
          </Card>
        )}
        {plan !== undefined && (
          <Card title="Put down a balance" className={styles.section}>
            <PlannerField
              label="Month"
              value={at}
              min={1}
              max={plan.months}
              kind="count"
              onChange={pickMonth}
            />
            <p className={styles.note}>
              {datesIn(`On ${day}: the balance after that month’s withdrawal.`)}
              {saved === undefined ? '' : ` Put down: ${shekels(saved.balance)}.`}
            </p>
            <div className={styles.grid}>
              <PlannerField
                label="Balance ₪"
                text="Balance"
                unit="₪"
                kind="money"
                max={1e12}
                value={entry?.balance ?? saved?.balance ?? 0}
                onChange={(balance) => {
                  setEntry({ balance, source: 'typed' });
                }}
              />
              <PlannerSelect
                label="Accounts to read"
                text="Read from"
                value={account}
                options={[
                  ['all', 'All my accounts'] as const,
                  ...real.map((a) => [String(a.id), a.name] as const),
                ]}
                onChange={setAccount}
              />
            </div>
            <div className={styles.actions}>
              <Button variant="primary" type="submit" disabled={busy || entry === null}>
                Save balance
              </Button>
              <Button disabled={busy} onClick={() => void read()}>
                Read from my portfolio
              </Button>
            </div>
            {entry?.source === 'portfolio' && (
              <p className={styles.note}>
                {datesIn(`Read from the portfolio’s value on ${day}: save it, or type over it.`)}
              </p>
            )}
            {error !== null && (
              <p className={styles.error} role="alert">
                {error}
              </p>
            )}
          </Card>
        )}
      </form>
      <div className={styles.results} aria-live="polite" aria-busy={today.isFetching}>
        {list.isError && (
          <p className={styles.error} role="alert">
            {errorText(list.error)}
          </p>
        )}
        {list.isSuccess && plans.length === 0 && (
          <PlannerGuide
            answers="How a withdrawal plan is doing against reality: where each month’s actual balance falls on the fan it was saved with, and the plan run again from today."
            steps={[
              'On the Withdraw tab, set up a plan on a capital of its own and Simulate it.',
              'Press Track this plan and name it: it is saved with its fan.',
              'Here, put down the balance month by month, typed or read from your portfolio.',
            ]}
          >
            <Button
              onClick={() => {
                useUiStore.getState().openPage('planner', 'withdraw');
              }}
            >
              Go to Withdraw
            </Button>
          </PlannerGuide>
        )}
        {detail.isError && (
          <p className={styles.error} role="alert">
            {errorText(detail.error)}
          </p>
        )}
        {plan !== undefined && today.isFetching && today.data === undefined && (
          <p className={styles.note}>Running the plan from today…</p>
        )}
        {today.isError && (
          <p className={styles.error} role="alert">
            {errorText(today.error)}
          </p>
        )}
        {plan !== undefined && today.data !== undefined && (
          <PlannerStory
            tab="track"
            sentence={todaySentence(plan, today.data)}
            warnings={today.data.warnings}
            assumptions={today.data.assumptions}
          />
        )}
        {plan !== undefined && (
          <>
            <h2 className={styles.heading}>The saved fan and the balances</h2>
            <PlannerBandChart
              label={`The balance after each month's withdrawal over ${format(plan.months, 'count')} months, as saved, with the balances put down`}
              points={points}
              format={shekels}
              legend={[
                'The median balance at the save, nominal',
                'Nine in ten of its worlds, and the middle half',
              ]}
              dots={plan.balances.map((b) => ({
                year: b.month / 12,
                value: b.balance,
                said: said(b),
              }))}
              dotsLegend="The balances put down"
            />
          </>
        )}
        {today.data !== undefined && <PlannerCards cards={todayCards(today.data)} />}
        {plan !== undefined && plan.balances.length > 0 && (
          <>
            <PlannerHeading
              csv="tracked balances"
              rows={plan.balances}
              fields={['month', 'day', 'balance', 'source', 'percentile']}
            >
              The balances put down
            </PlannerHeading>
            <div className={styles.tableFrame}>
              <table className={styles.table} aria-label="The balances put down">
                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Date</th>
                    <th>Balance</th>
                    <th>From</th>
                    <th>Percentile</th>
                    <th>
                      <span className="visually-hidden">Delete</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {plan.balances.map((b) => (
                    <tr key={b.month}>
                      <td>{format(b.month, 'count')}</td>
                      <td>{datesIn(b.day)}</td>
                      <td>{shekels(b.balance)}</td>
                      <td>{SOURCES[b.source]}</td>
                      <td>{format(b.percentile, 'count')}</td>
                      <td>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={busy}
                          aria-label={`Delete month ${String(b.month)}`}
                          onClick={() => {
                            void write(async () => {
                              await deleteTrackedBalance(plan, b.month);
                              return undefined;
                            });
                          }}
                        >
                          Delete
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
        {plan !== undefined && (
          <PlannerLearn page="plan-against-reality">The plan against reality</PlannerLearn>
        )}
      </div>
    </div>
  );
}
