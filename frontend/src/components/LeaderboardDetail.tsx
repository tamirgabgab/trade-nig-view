import type { LeaderboardRow, PassportRun } from '../api/leaderboard.ts';
import { AccountTable } from './AccountTable.tsx';
import { FamilyVerdict } from './FamilyVerdict.tsx';
import f from './ForecastPanel.module.css';
import { formatFraction } from './formatNumber.ts';
import t from './Leaderboard.module.css';
import { ratio, waitingText } from './leaderboardText.ts';
import type { ModelRole } from './modelRole.ts';
import { PassportSection } from './PassportSection.tsx';
import { datesIn } from './calendar.ts';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';

/**
 * A leaderboard row in full: its numbers, its account against holding (BT1), out-of-sample
 * summary, holdout and symbols; its robustness check (BT3); Save. QB3 (ADR 0147): on each symbol, whether it survives the
 * run's rows as one family.
 */
export function LeaderboardDetail({
  row,
  role,
  version,
  disabled,
  check,
  busy,
  onCheck,
  onSave,
}: {
  row: LeaderboardRow;
  /** The run's role (BT1); null: a run from before the roles. */
  role: ModelRole | null;
  version: number;
  disabled: boolean;
  /** Its robustness check, when it is the one asked for last (BT3). */
  check: PassportRun | null;
  /** A run goes on: no check starts. */
  busy: boolean;
  onCheck: () => void;
  onSave: () => void;
}) {
  const last = row.values;
  const h = row.holdout;
  const waits = waitingText(row);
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
      {role !== null && (
        <>
          <AccountTable
            name={row.name}
            role={role}
            account={row.account}
            passes={row.passes}
            holdout={h}
          />
          {row.account && waits !== null && <p className={f.note}>{waits}</p>}
          <PassportSection
            name={row.name}
            passport={row.passport}
            run={check}
            sharpe={row.account?.strategy.sharpe}
            disabled={busy}
            onCheck={onCheck}
          />
        </>
      )}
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
