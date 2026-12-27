import { Plus, X } from 'lucide-react';
import { useState } from 'react';

import { Button } from '../../components/Button.tsx';
import { formatDay } from '../../components/calendar.ts';
import { Card } from '../../components/Card.tsx';
import { DateField } from '../../components/DateField.tsx';
import { format } from '../../components/formatNumber.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { PatternField } from '../../components/PatternField.tsx';
import {
  MOST_DEPOSITS,
  MOST_ROWS,
  NEW_EVERY,
  readAmounts,
  readDeposits,
  useHindsightStore,
  type Change,
  type HindsightEvery,
  type Unit,
} from '../../store/hindsightStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerFold } from '../PlannerFold.tsx';
import { PlannerNumber } from '../PlannerNumber.tsx';
import { fieldError, useFieldProblem } from '../plannerProblem.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import own from './Hindsight.module.css';
import { HindsightDeposits } from './HindsightDeposits.tsx';

/** More typed deposits than this are one line, not a table. */
const SHOWN = 30;
const CURRENCIES = [
  ['ILS', 'Shekels'],
  ['USD', 'Dollars, at each day’s rate'],
] as const;
const UNITS: readonly (readonly [Unit, string])[] = [
  ['days', 'days'],
  ['weeks', 'weeks'],
  ['months', 'months'],
  ['years', 'years'],
];
const CHANGES: readonly (readonly [Change, string])[] = [
  ['same', 'The same each time'],
  ['raise', 'Rises'],
  ['list', 'One amount after another'],
];

const readList = (text: string) =>
  readAmounts(text) === null
    ? { problem: 'Type amounts with a comma and a space between them: 1000, 1500, 800.' }
    : { value: text.trim() };

/** When and how much is put in: one-off deposits, repeated ones, and the plan's end (MX3a). */
export function HindsightMoney() {
  const { deposits, every, currency, end } = useHindsightStore((s) => s.form);
  const update = useHindsightStore((s) => s.update);
  const startProblem = useFieldProblem('hindsight_start');
  const endProblem = useFieldProblem('hindsight_end');
  const unit = currency === 'ILS' ? '₪' : '$';
  const change = (index: number, changes: Partial<HindsightEvery>) => {
    update({ every: every.map((r, i) => (i === index ? { ...r, ...changes } : r)) });
  };
  return (
    <Card title="Money" className={styles.section}>
      <PlannerSelect
        className={[styles.inline, own.currency].join(' ')}
        label="Deposits in"
        value={currency}
        options={CURRENCIES}
        onChange={(picked) => {
          update({ currency: picked });
        }}
      />
      {deposits.length > SHOWN ? (
        <p className={styles.note}>
          {format(deposits.length, 'count')} deposits,{' '}
          {format(
            deposits.reduce((sum, d) => sum + d.amount, 0),
            'money',
            { currency: unit },
          )}{' '}
          in all, from {formatDay(deposits.map((d) => d.date).reduce((a, b) => (a < b ? a : b)))} to{' '}
          {formatDay(deposits.map((d) => d.date).reduce((a, b) => (a > b ? a : b)))}.{' '}
          <Button
            size="sm"
            onClick={() => {
              update({ deposits: [] });
            }}
          >
            Clear these deposits
          </Button>
        </p>
      ) : (
        <table className={styles.rows}>
          <thead>
            <tr>
              <th>Deposit on</th>
              <th>Amount</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {deposits.map((deposit, index) => (
              <tr key={index}>
                <td>
                  <DateField
                    id={index === 0 ? 'planner-hindsight-start' : undefined}
                    className={panel.control}
                    label={`Deposit date ${String(index + 1)}`}
                    value={deposit.date}
                    onChange={(date) => {
                      update({
                        deposits: deposits.map((d, i) => (i === index ? { ...d, date } : d)),
                      });
                    }}
                  />
                </td>
                <td>
                  <PlannerNumber
                    label={`Deposit amount ${String(index + 1)}`}
                    unit={unit}
                    kind="money"
                    value={deposit.amount}
                    min={1}
                    max={1e12}
                    step={100}
                    onChange={(amount) => {
                      update({
                        deposits: deposits.map((d, i) => (i === index ? { ...d, amount } : d)),
                      });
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
            ))}
          </tbody>
        </table>
      )}
      {fieldError('planner-hindsight-start', startProblem)}
      <div className={own.buttons}>
        <Button
          disabled={deposits.length >= SHOWN}
          onClick={() => {
            update({ deposits: [...deposits, { date: '', amount: 10_000 }] });
          }}
        >
          <Plus size={14} aria-hidden="true" />
          Add deposit
        </Button>
        <Button
          disabled={every.length >= MOST_ROWS}
          onClick={() => {
            update({ every: [...every, { ...NEW_EVERY, start: deposits[0]?.date ?? '' }] });
          }}
        >
          <Plus size={14} aria-hidden="true" />
          Add a repeated deposit
        </Button>
      </div>
      {every.map((row, index) => (
        <EveryRow
          key={index}
          row={row}
          n={index + 1}
          unit={unit}
          onChange={(changes) => {
            change(index, changes);
          }}
          onRemove={() => {
            update({ every: every.filter((_, i) => i !== index) });
          }}
        />
      ))}
      <PasteDeposits />
      <label className={styles.inline}>
        The plan ends on (empty: the last day with prices)
        <DateField
          id="planner-hindsight-end"
          describedBy={endProblem === null ? undefined : 'planner-hindsight-end-error'}
          label="The plan ends on"
          className={panel.control}
          optional
          value={end}
          onChange={(day) => {
            update({ end: day });
          }}
        />
        {fieldError('planner-hindsight-end', endProblem)}
      </label>
      <HindsightDeposits />
    </Card>
  );
}

/** A deposit every interval, and how its amount changes on the way. */
function EveryRow({
  row,
  n,
  unit,
  onChange,
  onRemove,
}: {
  row: HindsightEvery;
  n: number;
  unit: string;
  onChange: (changes: Partial<HindsightEvery>) => void;
  onRemove: () => void;
}) {
  const id = String(n);
  const amounts = row.change === 'list' ? readAmounts(row.amounts) : null;
  return (
    <fieldset className={own.every}>
      <legend>
        Repeated deposit {id}
        <button
          type="button"
          className={styles.remove}
          aria-label={`Remove repeated deposit ${id}`}
          onClick={onRemove}
        >
          <X size={14} aria-hidden="true" />
        </button>
      </legend>
      <div className={styles.grid}>
        <label>
          From
          <DateField
            className={panel.control}
            label={`Repeated from ${id}`}
            value={row.start}
            onChange={(start) => {
              onChange({ start });
            }}
          />
        </label>
        {row.change !== 'list' && (
          <PlannerField
            label={`Repeated amount ${id}`}
            text="Amount"
            unit={unit}
            kind="money"
            value={row.amount}
            min={1}
            max={1e12}
            step={100}
            onChange={(amount) => {
              onChange({ amount });
            }}
          />
        )}
        <PlannerField
          label={`Repeated every ${id}`}
          text="Every"
          kind="count"
          value={row.every}
          min={1}
          max={366}
          onChange={(every) => {
            onChange({ every });
          }}
        />
        <PlannerSelect
          label={`Interval ${id}`}
          text="Interval"
          value={row.unit}
          options={UNITS}
          onChange={(picked) => {
            onChange({ unit: picked });
          }}
        />
        {!(row.change === 'list' && row.listEnds) && (
          <PlannerField
            label={`Times ${id} (0: until the plan ends)`}
            text="Times (0: until the plan ends)"
            kind="count"
            value={row.times}
            max={MOST_DEPOSITS}
            onChange={(times) => {
              onChange({ times });
            }}
          />
        )}
        <PlannerSelect
          label={`The amount ${id}`}
          text="The amount"
          value={row.change}
          options={CHANGES}
          onChange={(change) => {
            onChange({ change });
          }}
        />
        {row.change === 'raise' && (
          <>
            <PlannerField
              label={`Raise % ${id}`}
              text="By"
              unit="%"
              value={row.raisePct}
              min={-99}
              max={100}
              step={0.5}
              onChange={(raisePct) => {
                onChange({ raisePct });
              }}
            />
            <PlannerField
              label={`Raise sum ${id}`}
              text="And by a sum"
              unit={unit}
              kind="money"
              value={row.raiseSum}
              min={-1e12}
              max={1e12}
              step={100}
              onChange={(raiseSum) => {
                onChange({ raiseSum });
              }}
            />
            <PlannerSelect
              label={`Raised ${id}`}
              text="Raised"
              value={row.raiseYearly ? 'year' : 'deposit'}
              options={[
                ['year', 'Once a year'],
                ['deposit', 'After every deposit'],
              ]}
              onChange={(when) => {
                onChange({ raiseYearly: when === 'year' });
              }}
            />
            <label className={panel.check}>
              <input
                type="checkbox"
                aria-label={`And with the CPI, yearly ${id}`}
                checked={row.indexed}
                onChange={(event) => {
                  onChange({ indexed: event.target.checked });
                }}
              />
              And with the CPI, yearly
            </label>
          </>
        )}
        {row.change === 'list' && (
          <>
            <label className={styles.wide}>
              Amounts, one after another
              <PatternField
                className={panel.control}
                label={`Amounts ${id}`}
                placeholder="1000, 1500, 800"
                parse={readList}
                amount
                value={row.amounts}
                onChange={(amounts) => {
                  onChange({ amounts });
                }}
              />
            </label>
            {amounts !== null && (
              <p className={[styles.note, styles.wide].join(' ')}>
                Read as {amounts.map((a) => format(a, 'money', { currency: unit })).join(', then ')}
                .
              </p>
            )}
            <label className={[panel.check, styles.wide].join(' ')}>
              <input
                type="checkbox"
                aria-label={`The deposits end with the list ${id}`}
                checked={row.listEnds}
                onChange={(event) => {
                  onChange({ listEnds: event.target.checked });
                }}
              />
              The deposits end with the list (else its last amount repeats)
            </label>
          </>
        )}
      </div>
    </fieldset>
  );
}

/** Exact dates and amounts from a spreadsheet's two columns. */
function PasteDeposits() {
  const [text, setText] = useState('');
  const [problem, setProblem] = useState<string | null>(null);
  const add = () => {
    const rows = readDeposits(text);
    if (typeof rows === 'string') {
      setProblem(rows);
      return;
    }
    const { form, update } = useHindsightStore.getState();
    const dated = form.deposits.filter((d) => d.date !== '');
    if (dated.length + rows.length > MOST_DEPOSITS) {
      setProblem(`At most ${format(MOST_DEPOSITS, 'count')} deposits.`);
      return;
    }
    update({ deposits: [...dated, ...rows].sort((a, b) => a.date.localeCompare(b.date)) });
    setText('');
    setProblem(null);
  };
  return (
    <PlannerFold title="Paste exact dates" state="" initiallyOpen={false}>
      <label className={styles.inline}>
        A date and an amount on each line
        <textarea
          className={own.paste}
          aria-label="Dates and amounts"
          aria-invalid={problem !== null || undefined}
          aria-describedby={problem === null ? undefined : 'hindsight-paste-error'}
          data-amount={text === '' ? undefined : ''}
          rows={4}
          spellCheck={false}
          placeholder={`${formatDay('2020-01-15')}  5000`}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            setProblem(null);
          }}
        />
      </label>
      {fieldError('hindsight-paste', problem)}
      <Button disabled={text.trim() === ''} onClick={add}>
        Add these deposits
      </Button>
    </PlannerFold>
  );
}
