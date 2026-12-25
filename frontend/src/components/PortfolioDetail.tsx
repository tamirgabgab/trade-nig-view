import { useState } from 'react';

import type { PassportRun } from '../api/leaderboard.ts';
import type { TrendRow, TrendRun } from '../api/trendPortfolio.ts';
import { StartTrendDialog } from '../agents/StartTrendDialog.tsx';
import { AccountTable } from './AccountTable.tsx';
import { Button } from './Button.tsx';
import { datesIn } from './calendar.ts';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';
import t from './Leaderboard.module.css';
import { ratio } from './leaderboardText.ts';
import { PassportSection } from './PassportSection.tsx';
import { symbolName } from './symbolName.ts';
import { pointText } from './trendText.ts';

/** A row of the trend portfolio in full (BT2): what it trades now, its account against holding,
 *  its robustness check (BT3), its newest shares and, for the search, each window's choice; and a
 *  paper account opened on it (BT4). */
export function PortfolioDetail({
  row,
  run,
  check,
  busy,
  onCheck,
}: {
  row: TrendRow;
  run: TrendRun;
  check: PassportRun | null;
  busy: boolean;
  onCheck: () => void;
}) {
  const [name = row.name] = row.name.split(':');
  const [opening, setOpening] = useState(false);
  const classic = run.sixty_forty;
  const cash = 1 - row.shares.reduce((sum, s) => sum + s.share, 0);
  return (
    <div aria-label={`Details of ${name}`}>
      <p className={f.note}>
        <strong>{name}.</strong>{' '}
        {row.way === 'average'
          ? 'It trades every choice at once, one equal part of the account for each rhythm.'
          : `Its choice now: ${row.model.map(pointText).join(' and ')}.`}{' '}
        Out of sample {datesIn(run.first ?? '')} to {datesIn(run.last ?? '')}:{' '}
        {formatFraction(row.invested)} of the account in the assets on average,{' '}
        {format(row.turnover, 'ratio')} times the account bought and sold a year,{' '}
        {format(row.rebalances, 'count')} rebalances.
      </p>
      <AccountTable
        name={name}
        role={run.config.role}
        account={row.account}
        passes={row.passes}
        holdout={row.holdout}
      />
      {classic && (
        <p className={f.note}>
          For information, 60% SPY and 40% IEF over the same days: {formatFraction(classic.cagr)} a
          year, Sharpe {ratio(classic.sharpe)}, deepest fall {formatFraction(classic.max_drawdown)}.
        </p>
      )}
      <PassportSection
        name={name}
        passport={row.passport}
        run={check}
        sharpe={row.account.strategy.sharpe}
        disabled={busy}
        onCheck={onCheck}
      />
      <Button
        size="sm"
        disabled={busy}
        title="Trade it on paper from the next session"
        onClick={() => {
          setOpening(true);
        }}
      >
        Open a paper account
      </Button>
      {opening && (
        <StartTrendDialog
          row={row}
          role={run.config.role}
          onClose={() => {
            setOpening(false);
          }}
        />
      )}
      <details>
        <summary>Its shares at the close of {datesIn(row.decided)}</summary>
        <table className={`${f.table} ${t.compact}`} aria-label={`Shares of ${name}`}>
          <thead>
            <tr>
              <th scope="col">Symbol</th>
              <th scope="col" title="The share of its trend times whose return is above cash">
                Trend
              </th>
              <th scope="col">Of the account</th>
            </tr>
          </thead>
          <tbody>
            {row.shares.map((s) => (
              <tr key={s.symbol}>
                <th scope="row">{symbolName(s.symbol)}</th>
                <td>{ratio(s.score)}</td>
                <td>{formatFraction(s.share)}</td>
              </tr>
            ))}
            <tr>
              <th scope="row">Cash</th>
              <td>—</td>
              <td>{formatFraction(cash)}</td>
            </tr>
          </tbody>
        </table>
      </details>
      {row.windows.length > 0 && (
        <details>
          <summary>What it chose in each window</summary>
          <table className={`${f.table} ${t.compact}`} aria-label={`Choices of ${name}`}>
            <thead>
              <tr>
                <th scope="col">From</th>
                <th scope="col">Choice</th>
              </tr>
            </thead>
            <tbody>
              {row.windows.map((w) => (
                <tr key={w.first}>
                  <th scope="row">{datesIn(w.first)}</th>
                  <td className={t.words}>{pointText(w.choice)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </div>
  );
}
