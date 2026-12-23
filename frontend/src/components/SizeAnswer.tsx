import { unitsNumber } from '../agents/ticketText.ts';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useDayEntryActions, type SizeResponse } from '../api/tradeSize.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import type { Part } from './SizeCheckView.tsx';
import styles from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { CRITERIA, freshText, LEVELS, LIMITS } from './sizingView.ts';
import { SizeWhy } from './SizeWhy.tsx';
import { symbolName } from './symbolName.ts';
import { Term } from './Term.tsx';
import { VerdictReasons } from './VerdictReasons.tsx';

/** The size's answer: the limits, the evidence, the check and today's entries (the tab's or one
 *  Desk step's part of it). */
export function SizeAnswer({
  s,
  stale,
  resting,
  symbol,
  entry,
  stop,
  decimals,
  part,
  noAdd,
}: {
  s: SizeResponse;
  stale: boolean;
  resting: boolean;
  symbol: string;
  entry: number;
  stop: number;
  decimals: number;
  part: Part | undefined;
  /** Why nothing is added to today's entries here, whatever the check says. */
  noAdd: string | undefined;
}) {
  const { add } = useDayEntryActions();
  const neitherWarn = useSettingsStore((x) => x.setupHistory.neither_warn);
  const [confirm, setConfirm] = useState(false);
  const side = s.side === 'long' ? 'Long' : 'Short';
  const loss = s.units * Math.abs(s.price - stop);
  const price = (x: number) => format(x, 'price', { decimals });
  const money = (x: number | null) => format(x, 'money', { currency: '$' });
  const blocked = !s.check.passed || s.units <= 0 || stale || noAdd !== undefined;
  const shows = (x: Part) => part === undefined || part === x;
  const fresh = s.fresh.price;
  // A resting order the price has already gone past would fill at once.
  const past =
    resting &&
    fresh !== null &&
    s.fresh.fresh &&
    (s.side === 'long' ? fresh < entry : fresh > entry);
  return (
    <>
      {shows('size') && (
        <section className={styles.section} aria-label="Size">
          <p className={styles.summary}>
            {side} {unitsNumber(s.units)} at {price(s.price)}: {money(-loss)} at the stop (a plan,
            not a guarantee)
            {s.binding !== null && <>, bound by {LIMITS[s.binding].toLowerCase()}</>}.
            {s.refused === 'stop_side' && ' The stop is on the wrong side of the entry.'}
            {s.refused === 'reward_risk' &&
              ` Reward to risk ${format(s.reward_risk, 'ratio')} is under your minimum (Settings, Day trading); at a fresh price the move may already have happened.`}
          </p>
          <p className={styles.note}>
            Last price: {freshText(s.fresh, decimals)}
            {!s.fresh.fresh && s.fresh.price !== null && ' (too old to size on)'}.
            {s.resized && ` Sized at it, the worse price for a ${s.side}.`}
            {past &&
              ` A resting order at ${price(entry)} is already past it: it would fill at once, at about the last price.`}{' '}
            Account:{' '}
            {s.account.source === 'paper' ? `paper account ${s.account.name ?? ''}` : 'Settings'},{' '}
            {money(s.account.equity)}, cash {money(s.account.cash)}.
          </p>
        </section>
      )}
      {shows('check') && (
        <section className={styles.section} aria-label="Check">
          <h3 className={styles.heading}>Pre-trade check</h3>
          <VerdictReasons verdict={s.check} />
          <p className={styles.note}>
            Today at the stops with this one: {money(-s.check.day_risk)}; with what correlates with
            it: {money(-s.check.correlated)}.
            {s.counted.length > 0 &&
              ` Counted: ${s.counted
                .map(
                  (c) =>
                    `${symbolName(c.symbol)} ${c.side} ${money(-c.loss)}${c.no_stop ? ' (no stop: 1-day 99% VaR)' : ''}${
                      c.closed
                        ? ' (closed today: in the day’s risk, not the correlated bet)'
                        : c.rho === null
                          ? ', ρ not measured: counted whole'
                          : `, ρ ${format(c.rho, 'ratio')}`
                    }`,
                )
                .join('; ')}.`}
          </p>
          {confirm ? (
            <div className={styles.summary} role="group" aria-label="Confirm the entry">
              Add {side.toLowerCase()} {unitsNumber(s.units)} at {price(s.price)}, stop{' '}
              {price(stop)}, to today’s entries? Only if you took it: it counts in today’s risk,
              trades and duplicates.{' '}
              <Button
                size="sm"
                variant="primary"
                disabled={add.isPending || blocked}
                onClick={() => {
                  add.mutate(
                    { symbol, side: s.side, entry: s.price, stop, units: s.units },
                    {
                      onSuccess: () => {
                        setConfirm(false);
                      },
                    },
                  );
                }}
              >
                Add it
              </Button>{' '}
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setConfirm(false);
                }}
              >
                Cancel
              </Button>
            </div>
          ) : (
            <Button
              size="sm"
              disabled={blocked}
              title={
                noAdd ??
                (blocked ? 'Only a ticket that passed, with a size, can be added' : undefined)
              }
              onClick={() => {
                setConfirm(true);
              }}
            >
              Add to today’s entries
            </Button>
          )}
          {add.isError && (
            <p className={styles.empty} role="alert">
              Not added: {errorText(add.error)}
            </p>
          )}
        </section>
      )}
      {shows('size') && (
        <section className={styles.section} aria-label="Limits">
          <table className={styles.table} aria-label="Sizing limits">
            <thead>
              <tr>
                <th scope="col">Limit</th>
                <th scope="col">Allows</th>
                <th scope="col">Units</th>
              </tr>
            </thead>
            <tbody>
              {s.rows.map((r) => (
                <tr key={r.id} aria-current={r.id === s.binding ? 'true' : undefined}>
                  <th scope="row">
                    <Term>{LIMITS[r.id]}</Term>
                    {r.id === s.binding && ' (binding)'}
                  </th>
                  <td>
                    {r.money !== null
                      ? money(r.money)
                      : r.id === 'kelly' && s.kelly === null
                        ? 'Not computed'
                        : 'Off'}
                  </td>
                  <td>{r.units === null ? '—' : unitsNumber(r.units)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={styles.note}>
            {s.kelly === null
              ? 'Kelly: no History Run on this drawing (Run it in the History tab), so the ladder reads it as thin.'
              : `Kelly at the hit rate's lower bound: ${format(s.kelly, 'fraction')} of the account at risk.`}
            {s.neither !== null &&
              ` ${format(s.neither, 'fraction')} of the firings hit neither side: Kelly reads only the target and stop exits.`}
            {s.neither !== null &&
              s.neither > neitherWarn &&
              ` That is over your ${format(neitherWarn, 'fraction')} line (Settings, Day trading): the target or the stop may be too far for the horizon.`}
          </p>
        </section>
      )}
      {shows('why') && <SizeWhy e={s.explain} decimals={decimals} />}
      {shows('size') && (
        <section className={styles.section} aria-label="Evidence ladder">
          <h3 className={styles.heading}>
            Evidence: <Badge>{LEVELS[s.ladder.level]}</Badge> (up to{' '}
            {format(s.ladder.cap, 'fraction')} of the max loss a trade)
          </h3>
          {s.ladder.criteria.length > 0 && (
            <div className={styles.scroll}>
              <table className={styles.table} aria-label="Evidence criteria">
                <thead>
                  <tr>
                    <th scope="col">Criterion</th>
                    <th scope="col">Value</th>
                    <th scope="col">Moderate</th>
                    <th scope="col">Strong</th>
                  </tr>
                </thead>
                <tbody>
                  {s.ladder.criteria.map((c) => (
                    <tr key={c.name}>
                      <th scope="row">
                        <Term>{CRITERIA[c.name]}</Term>
                      </th>
                      <td>
                        {c.value === null
                          ? 'Not measured'
                          : format(c.value, c.name === 'firings' ? 'count' : 'fraction')}
                      </td>
                      <td>{c.moderate === null ? 'Skipped' : c.moderate ? 'Yes' : 'No'}</td>
                      <td>{c.strong === null ? 'Skipped' : c.strong ? 'Yes' : 'No'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </>
  );
}
