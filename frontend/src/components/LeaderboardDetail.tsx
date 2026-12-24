import { Fragment } from 'react';

import type { LeaderboardRow } from '../api/leaderboard.ts';
import { FamilyVerdict } from './FamilyVerdict.tsx';
import f from './ForecastPanel.module.css';
import { formatFraction } from './formatNumber.ts';
import t from './Leaderboard.module.css';
import { passText, ratio } from './leaderboardText.ts';
import { ROLES, type ModelRole } from './modelRole.ts';
import { datesIn } from './calendar.ts';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';

type Against = NonNullable<LeaderboardRow['account']>;

const ACCOUNT_ROWS: readonly [string, (a: Against) => string, (a: Against) => string][] = [
  [
    'Return a year',
    (a) => formatFraction(a.strategy.cagr),
    (a) => formatFraction(a.buy_and_hold.cagr),
  ],
  ['After tax', (a) => formatFraction(a.after_tax), (a) => formatFraction(a.hold_after_tax)],
  ['Sharpe', (a) => ratio(a.strategy.sharpe), (a) => ratio(a.buy_and_hold.sharpe)],
  [
    'Deepest fall',
    (a) => formatFraction(a.strategy.max_drawdown),
    (a) => formatFraction(a.buy_and_hold.max_drawdown),
  ],
];

/** BT1 (ADR 0259): the model on one account over all its symbols, beside holding them all. */
function AccountTable({ row, role }: { row: LeaderboardRow; role: ModelRole }) {
  const held = row.holdout?.account;
  const parts = [row.account, held].filter((a) => a !== null && a !== undefined);
  if (parts.length === 0) return null;
  return (
    <>
      <p className={f.note}>
        {ROLES[role]}, on one account of all its symbols? Out of sample: {passText(row.passes)}. On
        the holdout: {passText(row.holdout?.passes)}.
      </p>
      <table
        className={`${f.table} ${t.compact} ${t.account}`}
        aria-label={`Account of ${row.name}`}
      >
        <thead>
          <tr>
            <td />
            {row.account && (
              <th colSpan={2} scope="colgroup">
                Out of sample
              </th>
            )}
            {held && (
              <th colSpan={2} scope="colgroup">
                Holdout
              </th>
            )}
          </tr>
          <tr>
            <td />
            {parts.map((_, i) => (
              <Fragment key={i}>
                <th>Model</th>
                <th>Holding</th>
              </Fragment>
            ))}
          </tr>
        </thead>
        <tbody>
          {ACCOUNT_ROWS.map(([name, mine, holding]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              {parts.map((a, i) => (
                <Fragment key={i}>
                  <td>{mine(a)}</td>
                  <td>{holding(a)}</td>
                </Fragment>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className={f.note}>
        After tax is an estimate for information, not part of the judgement: 25% a year on the
        model&apos;s realised gains and interest, and on holding&apos;s gain when it is sold at the
        end.
      </p>
    </>
  );
}

/**
 * A leaderboard row in full: its numbers, its account against holding (BT1), out-of-sample
 * summary, holdout and symbols; Save. QB3 (ADR 0147): on each symbol, whether it survives the
 * run's rows as one family.
 */
export function LeaderboardDetail({
  row,
  role,
  version,
  disabled,
  onSave,
}: {
  row: LeaderboardRow;
  /** The run's role (BT1); null: a run from before the roles. */
  role: ModelRole | null;
  version: number;
  disabled: boolean;
  onSave: () => void;
}) {
  const last = row.values;
  const h = row.holdout;
  return (
    <div aria-label={`Details of ${row.name}`}>
      <p className={f.note}>
        <strong>{row.name}.</strong> {datesIn(row.description)}{' '}
        {last !== null
          ? `The last window chose ${row.axes.map((a, i) => `${a} ${String(last[i] ?? '')}`).join(', ')}.`
          : 'No window chose a point.'}{' '}
        Out of sample, a symbol: median Sharpe {ratio(row.median_sharpe)}, return a year{' '}
        {formatFraction(row.median_return)} (buy-and-hold {formatFraction(row.median_hold_return)}),
        worst drawdown {formatFraction(row.worst_drawdown)}.
      </p>
      {h !== null && h !== undefined && (
        <p className={f.note} aria-label={`Holdout of ${row.name}`}>
          Holdout from {datesIn(h.first)}: beat buy-and-hold on {h.beat} of {h.symbols.length}{' '}
          symbols; median return a year {formatFraction(h.median_return)} against{' '}
          {formatFraction(h.median_hold_return)}; {h.trades} trades.
        </p>
      )}
      {role !== null && <AccountTable row={row} role={role} />}
      <div
        className={t.frame}
        tabIndex={0}
        role="group"
        aria-label={`Symbols of ${row.name}, scrolls sideways`}
      >
        <table className={`${f.table} ${t.compact}`} aria-label={`Symbols of ${row.name}`}>
          <thead>
            <tr>
              <th>Symbol</th>
              <th>DSR</th>
              <th>Return</th>
              <th title="Buy-and-hold over the same bars">B&amp;H</th>
              <th>Trades</th>
              <th title="This row among the run's rows on the symbol, against buy-and-hold (QB3)">
                Family
              </th>
            </tr>
          </thead>
          <tbody>
            {row.symbols.map((s) => (
              <tr
                key={s.symbol}
                title={
                  s.note ??
                  `Out of sample ${datesIn(s.first ?? '')} to ${datesIn(s.last ?? '')}, ${String(s.trials)} trials`
                }
              >
                <th scope="row">{symbolName(s.symbol)}</th>
                <td>{ratio(s.deflated_sharpe)}</td>
                <td>{formatFraction(s.strategy?.cagr)}</td>
                <td>{formatFraction(s.buy_and_hold?.cagr)}</td>
                <td>{s.trades ?? s.strategy?.trades ?? '—'}</td>
                <td className={t.verdict}>
                  <FamilyVerdict row={s.family} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Button
        size="sm"
        disabled={disabled}
        title="Run it on the holdout (if not yet) and save it as a strategy"
        onClick={onSave}
      >
        Save as v{version}
      </Button>
    </div>
  );
}
