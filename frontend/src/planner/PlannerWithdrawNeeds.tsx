import { Plus, X } from 'lucide-react';

import panel from '../components/IndicatorSettingsPanel.module.css';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';
import { DateField } from '../components/DateField.tsx';
import type { WithdrawEvent, WithdrawNeeds } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerNumber } from './PlannerNumber.tsx';

const KINDS = [
  ['spend', 'A need'],
  ['inflow', 'Money in'],
] as const;

interface PlannerWithdrawNeedsProps {
  needs: WithdrawNeeds;
  set: (changes: Partial<WithdrawNeeds>) => void;
  /** The tab's one date of birth (the pension's age, and both phases' ages). */
  birth: string;
  setBirth: (birth: string) => void;
  /** The plan's first day: a new event is dated a year after it. */
  start: string;
}

/**
 * The needs beside the rule (TY3): a pension from an age, a personal inflation above the CPI,
 * and dated needs or money that comes in, once or every so many years. A pension lowers what a
 * rule of an amount sells and adds to a rule of a share's income.
 */
export function PlannerWithdrawNeeds({
  needs,
  set,
  birth,
  setBirth,
  start,
}: PlannerWithdrawNeedsProps) {
  const { events } = needs;
  const change = (index: number, changes: Partial<WithdrawEvent>) => {
    set({ events: events.map((e, i) => (i === index ? { ...e, ...changes } : e)) });
  };
  const [year = 2025, month = '01', day = '01'] = start.split('-');
  const added: WithdrawEvent = {
    kind: 'spend',
    amount: 50_000,
    on: `${String(Number(year) + 1)}-${month}-${day}`,
    every: 0,
    label: '',
  };
  return (
    <Card title="Needs and income" className={styles.section}>
      <div className={styles.grid}>
        <label>
          Born on
          <DateField label="Born on" className={panel.control} value={birth} onChange={setBirth} />
        </label>
        <PlannerField
          label="Pension ₪ a month, net"
          unit="₪"
          text="Pension, a month, net"
          kind="money"
          value={needs.pension}
          max={1e9}
          step={500}
          onChange={(pension) => {
            set({ pension });
          }}
        />
        <PlannerField
          label="Pension from age"
          value={needs.pensionAge}
          max={120}
          step={1}
          onChange={(pensionAge) => {
            set({ pensionAge });
          }}
        />
        <PlannerField
          label="Personal inflation % a year"
          unit="%"
          text="Personal inflation, a year"
          value={needs.extra}
          min={-5}
          max={20}
          step={0.5}
          onChange={(extra) => {
            set({ extra });
          }}
        />
      </div>
      {events.length > 0 && (
        <table className={styles.rows} aria-label="Dated needs and money in">
          <thead>
            <tr>
              <th>Kind</th>
              <th>Amount ₪</th>
              <th>On</th>
              <th title="0: once">Every, years</th>
              <th>What</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {events.map((event, index) => {
              const n = String(index + 1);
              return (
                <tr key={index}>
                  <td>
                    <select
                      className={panel.control}
                      aria-label={`Kind ${n}`}
                      value={event.kind}
                      onChange={(e) => {
                        change(index, { kind: e.target.value === 'inflow' ? 'inflow' : 'spend' });
                      }}
                    >
                      {KINDS.map(([value, text]) => (
                        <option key={value} value={value}>
                          {text}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <PlannerNumber
                      label={`Amount ${n}`}
                      unit="₪"
                      kind="money"
                      value={event.amount}
                      min={1}
                      max={1e9}
                      step={1_000}
                      onChange={(amount) => {
                        change(index, { amount });
                      }}
                    />
                  </td>
                  <td>
                    <DateField
                      label={`On ${n}`}
                      className={panel.control}
                      value={event.on}
                      onChange={(on) => {
                        change(index, { on });
                      }}
                    />
                  </td>
                  <td>
                    <PlannerNumber
                      label={`Every ${n}`}
                      value={event.every}
                      max={100}
                      onChange={(every) => {
                        change(index, { every: Math.round(every) });
                      }}
                    />
                  </td>
                  <td>
                    <input
                      className={panel.control}
                      aria-label={`What ${n}`}
                      value={event.label}
                      maxLength={60}
                      placeholder="e.g. a car"
                      onChange={(e) => {
                        change(index, { label: e.target.value });
                      }}
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className={styles.remove}
                      aria-label={`Remove need ${n}`}
                      onClick={() => {
                        set({ events: events.filter((_, i) => i !== index) });
                      }}
                    >
                      <X size={14} aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <Button
        disabled={events.length >= 100}
        onClick={() => {
          set({ events: [...events, added] });
        }}
      >
        <Plus size={14} aria-hidden="true" />
        Add a need or money in
      </Button>
      <p className={styles.note}>
        In shekels of the first day, rising with the CPI and the personal inflation; a date falls on
        the first month date on or after it. A need is paid before the month’s income; a pension
        lowers what a fixed amount, guardrails or a target sell, and adds to the income of a
        percent, VPW or a floor and a ceiling. Born on is also both phases’ age.
      </p>
      <PlannerLearn page="withdrawals">Needs, a pension and money in</PlannerLearn>
    </Card>
  );
}
