import type { Passport } from '../api/leaderboard.ts';
import { datesIn } from './calendar.ts';
import f from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import t from './Leaderboard.module.css';
import { passText, ratio } from './leaderboardText.ts';
import { PASSPORT_TESTS, testResult } from './passportText.ts';

/** A robustness check's six tests (BT3, ADR 0261): passed or not, and what was left. */
export function PassportTable({ passport: p, name }: { passport: Passport; name: string }) {
  const role = p.tests.some((x) => x.roles !== null && x.roles !== undefined);
  return (
    <>
      <table className={`${f.table} ${t.compact}`} aria-label={`Robustness of ${name}`}>
        <thead>
          <tr>
            <th scope="col">Test</th>
            <th scope="col">Result</th>
            <th scope="col">Passed</th>
            {role && (
              <th scope="col" title="The runs whose account still does what the models are for">
                Role kept
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {p.tests.map((x) => (
            <tr key={x.id}>
              <th scope="row" title={PASSPORT_TESTS[x.id][1]}>
                {PASSPORT_TESTS[x.id][0]}
              </th>
              <td className={t.words}>{testResult(x)}</td>
              <td>{passText(x.passed)}</td>
              {role && (
                <td>
                  {x.roles === null || x.roles === undefined
                    ? '—'
                    : `${format(x.roles, 'count')}/${format(x.runs, 'count')}`}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      <p className={f.note}>
        Checked {datesIn(p.made)} on the days before the holdout, where its Sharpe is{' '}
        {ratio(p.sharpe)}. A test passes when at least {format(p.keep_pct, 'count')}% of it is left.
        Nothing was chosen again, and no better number is shown: it is a check, not a search.
      </p>
    </>
  );
}
