import { Plus, X } from 'lucide-react';

import panel from '../components/IndicatorSettingsPanel.module.css';
import {
  usePlannerStore,
  type PlannerDeposit,
  type PlannerRecurring,
} from '../store/plannerStore.ts';
import { useEquityStore } from '../store/equityStore.ts';
import { plansRequest } from './equityPlan.ts';
import styles from './Planner.module.css';
import { PlannerNumber } from './PlannerNumber.tsx';
import { DateField } from '../components/DateField.tsx';
import { Fragment } from 'react';

import { PROBLEM_FIELDS, fieldError, useFieldProblem } from './plannerProblem.tsx';
import { maskClock, parseClock } from '../components/dateText.ts';
import { PatternField } from '../components/PatternField.tsx';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';

const NEW_DEPOSIT: PlannerDeposit = { date: '', amount: 10_000, time: '' };
const NEW_RECURRING: PlannerRecurring = {
  start: '',
  amount: 1000,
  everyMonths: 1,
  count: 12,
  indexed: false,
};

/** A deposit's time of day, as typed (24 hours). */
function readClock(text: string): { value: string } | { problem: string } {
  const time = parseClock(text);
  return time === null
    ? { problem: 'Not a time: type it as HH:MM, 00:00 to 23:59.' }
    : { value: time };
}

/** One-off deposits, recurring deposits and the day everything is sold. */
export function PlannerDeposits() {
  const { deposits, recurring, end, equity } = usePlannerStore((s) => s.form);
  // Only why there is no plan yet: a change on the Equity tab redraws the deposits only then.
  const missing = useEquityStore((s) => {
    // Only whether there is a plan: the CPI does not change that.
    const plans = plansRequest(s, new Date().getFullYear(), 0);
    return typeof plans === 'string' ? plans : null;
  });
  const update = usePlannerStore((s) => s.update);
  const changeDeposit = (index: number, changes: Partial<PlannerDeposit>) => {
    update({ deposits: deposits.map((d, i) => (i === index ? { ...d, ...changes } : d)) });
  };
  const changeRecurring = (index: number, changes: Partial<PlannerRecurring>) => {
    update({ recurring: recurring.map((r, i) => (i === index ? { ...r, ...changes } : r)) });
  };
  // A run's error about the start is shown under the first deposit, one-off or recurring.
  const startProblem = useFieldProblem('deposits');
  const sellProblem = useFieldProblem('sell');
  const dates = [...deposits.map((d) => d.date), ...recurring.map((r) => r.start)];
  const first = dates.reduce(
    (best, day, i) => (day !== '' && (dates[best] === '' || day < (dates[best] ?? '')) ? i : best),
    0,
  );
  const [startId] = PROBLEM_FIELDS['deposits'] ?? [];
  const [sellId] = PROBLEM_FIELDS['sell'] ?? [];
  const at = (i: number) =>
    i === first
      ? { id: startId, describedBy: startProblem === null ? undefined : `${startId ?? ''}-error` }
      : {};
  // The start's error takes a row of its own under the first deposit: the date cell is narrow.
  const startRow = (i: number, columns: number) =>
    i === first &&
    startProblem !== null && (
      <tr>
        <td colSpan={columns}>{fieldError(startId, startProblem)}</td>
      </tr>
    );
  return (
    <Card title="Deposits (₪)" className={styles.section}>
      <table className={`${styles.rows} ${styles.deposits}`}>
        <thead>
          <tr>
            <th>Date</th>
            <th>Amount</th>
            <th title="Israel time of the purchase, if known; else the fill model decides">Time</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {deposits.map((deposit, index) => (
            <Fragment key={index}>
              <tr>
                <td>
                  <DateField
                    {...at(index)}
                    className={panel.control}
                    label={`Deposit date ${String(index + 1)}`}
                    value={deposit.date}
                    onChange={(day) => {
                      changeDeposit(index, { date: day });
                    }}
                  />
                </td>
                <td>
                  <PlannerNumber
                    label={`Deposit amount ${String(index + 1)}`}
                    unit="₪"
                    kind="money"
                    value={deposit.amount}
                    min={1}
                    step={100}
                    onChange={(amount) => {
                      changeDeposit(index, { amount });
                    }}
                  />
                </td>
                <td>
                  <PatternField
                    className={panel.control}
                    label={`Deposit time ${String(index + 1)}`}
                    optional
                    placeholder="HH:MM"
                    parse={readClock}
                    mask={maskClock}
                    value={deposit.time}
                    onChange={(time) => {
                      changeDeposit(index, { time });
                    }}
                  />
                </td>
                <td>
                  <button
                    type="button"
                    className={styles.remove}
                    aria-label={`Remove deposit ${String(index + 1)}`}
                    onClick={() => {
                      update({ deposits: deposits.filter((_, i) => i !== index) });
                    }}
                  >
                    <X size={14} aria-hidden="true" />
                  </button>
                </td>
              </tr>
              {startRow(index, 4)}
            </Fragment>
          ))}
        </tbody>
      </table>
      <Button
        onClick={() => {
          update({ deposits: [...deposits, NEW_DEPOSIT] });
        }}
      >
        <Plus size={14} aria-hidden="true" />
        Add deposit
      </Button>
      <table className={`${styles.rows} ${styles.recurring}`}>
        <thead>
          <tr>
            <th>Recurring from</th>
            <th>Amount</th>
            <th title="Months between deposits">Every</th>
            <th title="Number of deposits">Times</th>
            <th title="Raise the amount once a year with the CPI">CPI</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {recurring.map((plan, index) => (
            <Fragment key={index}>
              <tr>
                <td>
                  <DateField
                    {...at(deposits.length + index)}
                    className={panel.control}
                    label={`Recurring start ${String(index + 1)}`}
                    value={plan.start}
                    onChange={(day) => {
                      changeRecurring(index, { start: day });
                    }}
                  />
                </td>
                <td>
                  <PlannerNumber
                    label={`Recurring amount ${String(index + 1)}`}
                    unit="₪"
                    kind="money"
                    value={plan.amount}
                    min={1}
                    step={100}
                    onChange={(amount) => {
                      changeRecurring(index, { amount });
                    }}
                  />
                </td>
                <td>
                  <PlannerNumber
                    label={`Months between deposits ${String(index + 1)}`}
                    value={plan.everyMonths}
                    min={1}
                    max={12}
                    onChange={(everyMonths) => {
                      changeRecurring(index, { everyMonths: Math.round(everyMonths) });
                    }}
                  />
                </td>
                <td>
                  <PlannerNumber
                    label={`Number of deposits ${String(index + 1)}`}
                    value={plan.count}
                    min={1}
                    max={1200}
                    onChange={(count) => {
                      changeRecurring(index, { count: Math.round(count) });
                    }}
                  />
                </td>
                <td>
                  <input
                    type="checkbox"
                    aria-label={`Index to the CPI ${String(index + 1)}`}
                    checked={plan.indexed}
                    onChange={(event) => {
                      changeRecurring(index, { indexed: event.target.checked });
                    }}
                  />
                </td>
                <td>
                  <button
                    type="button"
                    className={styles.remove}
                    aria-label={`Remove recurring deposit ${String(index + 1)}`}
                    onClick={() => {
                      update({ recurring: recurring.filter((_, i) => i !== index) });
                    }}
                  >
                    <X size={14} aria-hidden="true" />
                  </button>
                </td>
              </tr>
              {startRow(deposits.length + index, 6)}
            </Fragment>
          ))}
        </tbody>
      </table>
      <Button
        onClick={() => {
          update({ recurring: [...recurring, NEW_RECURRING] });
        }}
      >
        <Plus size={14} aria-hidden="true" />
        Add recurring deposit
      </Button>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={equity}
          onChange={(event) => {
            update({ equity: event.target.checked });
          }}
        />
        Add the Equity tab’s sales as deposits
      </label>
      {equity && (
        <p className={styles.note}>
          {missing !== null
            ? `The Equity tab has no plan yet: ${missing}`
            : 'Each lot’s net on its sale day, the lots still held sold on the last trading day before the end, and the ESPP’s refunds: listed under the results.'}
        </p>
      )}
      <label className={styles.inline}>
        Sell everything on
        <DateField
          id={sellId}
          describedBy={sellProblem === null ? undefined : `${sellId ?? ''}-error`}
          label="Sell everything on"
          className={panel.control}
          value={end}
          onChange={(day) => {
            update({ end: day });
          }}
        />
        {fieldError(sellId, sellProblem)}
      </label>
    </Card>
  );
}
