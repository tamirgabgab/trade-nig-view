import type { ReactNode } from 'react';

import type { PlanSummary } from '../api/tradePlan.ts';
import styles from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { pct2 as pct, rMultiple as r } from './formatStats.ts';
import { Term } from './Term.tsx';

/** A row of the Chances table: its label, its tooltip and its cell of one summary. */
type ChanceRow = readonly [string, string | undefined, (s: PlanSummary) => ReactNode];

/** The Chances table's rows; with the session clock, the paths still open at flat-by and their
 *  price then (5 %, median, 95 %). */
function chanceRows(
  h: number,
  reference: number | null,
  clock: boolean,
  price: (x: number) => string,
  entry: number | undefined,
): ChanceRow[] {
  const rows: ChanceRow[] = [
    ['Entry filled', undefined, (s) => pct(s.pFill)],
    [
      'Target first',
      'Given the fill; the range gives every bar that touched both levels to the stop, then to the target',
      (s) => `${pct(s.pTarget)} (${pct(s.pTargetBounds[0])}–${pct(s.pTargetBounds[1])})`,
    ],
    ['Stop first', undefined, (s) => pct(s.pStop)],
    [
      clock
        ? `Neither by bar ${format(h, 'count')} or flat-by`
        : `Neither by bar ${format(h, 'count')}`,
      undefined,
      (s) => pct(s.pNeither),
    ],
  ];
  if (clock) {
    const fan = (i: number) => (s: PlanSummary) => {
      const x = s.flatFan?.[i];
      if (x === undefined) return '–';
      // The fan as prices and as % from the entry (DT17, A8: the DT2 answer).
      return entry === undefined
        ? price(x)
        : `${price(x)} (${format((x / entry - 1) * 100, 'percent', { signed: true })})`;
    };
    rows.push(
      [
        'Still open at flat-by',
        'Given the fill: closed at flat-by, wherever the price was',
        (s) => pct(s.pFlat),
      ],
      ['Price at flat-by, 5%', 'Of the paths still open at flat-by', fan(0)],
      ['Price at flat-by, median', undefined, fan(1)],
      ['Price at flat-by, 95%', undefined, fan(2)],
    );
  }
  rows.push(
    ['Mean bars to the exit', undefined, (s) => format(s.bars, 'number')],
    ['Expected result', undefined, (s) => `${r(s.evR)} (${pct(s.evReturn)})`],
    ['Loss when stopped', 'Gaps beyond the stop make it worse than -1R', (s) => r(s.lossR)],
    [
      'Kelly',
      'E[R] / E[R²]: the fraction of the account to risk, if the odds were exact',
      (s) => (s.kelly === null || s.kelly <= 0 ? '0 (no edge)' : pct(s.kelly)),
    ],
    [
      'Brownian reference',
      "Gambler's ruin with the history's drift, no time limit",
      () => pct(reference),
    ],
  );
  return rows;
}

/** The plan's chances: one column, or all history beside the recent window (DT2). */
export function ChancesTable({
  h,
  reference,
  decimals,
  all,
  recent,
  entry,
}: {
  h: number;
  reference: number | null;
  decimals: number;
  all: PlanSummary;
  recent?: { label: string; s: PlanSummary | null; why: string | null } | undefined;
  /** The entry's price: the flat-by fan also as % from it. */
  entry?: number | undefined;
}) {
  const rows = chanceRows(
    h,
    reference,
    recent !== undefined,
    (x) => format(x, 'price', { decimals }),
    entry,
  );
  return (
    <table className={styles.table} aria-label="Plan chances">
      {recent !== undefined && (
        <thead>
          <tr>
            <th scope="col">Chance</th>
            <th scope="col">All history</th>
            <th scope="col">{recent.label}</th>
          </tr>
        </thead>
      )}
      <tbody>
        {rows.map(([label, title, cell]) => (
          <tr key={label}>
            <th scope="row">
              <Term note={title}>{label}</Term>
            </th>
            <td>{cell(all)}</td>
            {recent !== undefined && (
              <td>{recent.s === null ? (recent.why ?? 'too few') : cell(recent.s)}</td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
