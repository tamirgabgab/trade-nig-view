import { Fragment } from 'react';

import type { LeaderboardRow } from '../api/leaderboard.ts';
import f from './ForecastPanel.module.css';
import { formatFraction } from './formatNumber.ts';
import t from './Leaderboard.module.css';
import { passText, ratio } from './leaderboardText.ts';
import { ROLES, type ModelRole } from './modelRole.ts';

export type Against = NonNullable<LeaderboardRow['account']>;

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
export function AccountTable({
  name: title,
  role,
  account,
  passes,
  holdout,
}: {
  name: string;
  role: ModelRole;
  account: Against | null | undefined;
  passes: boolean | null | undefined;
  holdout: { account?: Against | null; passes?: boolean | null } | null | undefined;
}) {
  const held = holdout?.account;
  const parts = [account, held].filter((a) => a !== null && a !== undefined);
  if (parts.length === 0) return null;
  return (
    <>
      <p className={f.note}>
        {ROLES[role]}, on one account of all its symbols? Out of sample: {passText(passes)}. On the
        holdout: {passText(holdout?.passes)}.
      </p>
      <table className={`${f.table} ${t.compact} ${t.account}`} aria-label={`Account of ${title}`}>
        <thead>
          <tr>
            <td />
            {account && (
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
