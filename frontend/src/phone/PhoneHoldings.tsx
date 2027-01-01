import { ChevronRight } from 'lucide-react';

import type { LedgerAccount, LedgerHoldings, LedgerOverview } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { CashTable } from '../portfolio/CashTable.tsx';
import {
  holdingCell,
  holdingRows,
  holdingTotal,
  type HoldingRow,
} from '../portfolio/holdingRows.tsx';
import { holdingId } from '../portfolio/ledgerView.ts';
import { Warnings } from '../portfolio/Warnings.tsx';
import { HOLDING_COLUMNS, type HoldingColumn } from '../store/portfolioSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { SHOWS, useHoldingsShow } from './holdingsShow.ts';
import styles from './Phone.module.css';

/** What a tap on a row opens, in this order. */
const DETAILS: readonly HoldingColumn[] = [
  'units',
  'price',
  'average_cost',
  'cost',
  'cost_ils',
  'gain',
  'gain_pct',
  'day',
  'weight',
];

/**
 * The holdings on the phone (PH2): two lines each, the largest first, in place of the computer's
 * table; the same cells of the same rows (`holdingRows`). A tap opens the rest of a holding.
 */
export function PhoneHoldings({
  data,
  overview,
  accounts,
  account,
}: {
  data: LedgerHoldings;
  overview: LedgerOverview | undefined;
  accounts: readonly LedgerAccount[];
  account: number | null;
}) {
  const shows = useHoldingsShow((s) => s.shows);
  const nameOf = (id: number) => accounts.find((a) => a.id === id)?.name ?? '';
  const mine = <T extends { account_id: number }>(rows: readonly T[]) =>
    account === null ? rows : rows.filter((r) => r.account_id === account);
  const many = account === null && accounts.length > 1;
  const rows = holdingRows(mine(data.holdings), overview, many ? nameOf : null).sort(
    (a, b) => (b.value ?? -1) - (a.value ?? -1),
  );
  const total = holdingTotal(rows);
  return (
    <>
      <div className={styles.switch}>
        <SegmentedControl
          label="Beside each holding"
          options={SHOWS}
          value={shows}
          onChange={(next) => {
            useHoldingsShow.setState({ shows: next });
          }}
        />
      </div>
      <Warnings of={data.warnings} />
      {rows.length === 0 ? (
        <p>Nothing is held here.</p>
      ) : (
        <ul className={styles.holdings} aria-label="Holdings">
          {rows.map((r) => (
            <li key={holdingId(r)}>
              <details>
                <summary className={styles.holding}>
                  <ChevronRight size={16} aria-hidden="true" />
                  <span className={styles.name}>
                    {r.symbol}
                    {many && <small>{r.account}</small>}
                  </span>
                  <strong>{holdingCell(r, 'value')}</strong>
                  <small>
                    {holdingCell(r, 'units')} × {holdingCell(r, 'price')}
                  </small>
                  <span>
                    {shows === 'day' ? (
                      holdingCell(r, 'day')
                    ) : (
                      <>
                        {holdingCell(r, 'gain')} ({holdingCell(r, 'gain_pct')})
                      </>
                    )}
                  </span>
                </summary>
                <Details of={r} />
              </details>
            </li>
          ))}
          {overview !== undefined && (
            <li className={`${styles.holding} ${styles.sum}`}>
              <span className={styles.name}>Total</span>
              <strong>{total.value}</strong>
              <small />
              <span>
                {shows === 'day' ? (
                  total.day
                ) : (
                  <>
                    {total.gain} ({total.gain_pct})
                  </>
                )}
              </span>
            </li>
          )}
        </ul>
      )}
      {(mine(data.cash).length > 0 || mine(data.balances).length > 0) && (
        <CashTable cash={mine(data.cash)} balances={mine(data.balances)} accountOf={nameOf} />
      )}
    </>
  );
}

function Details({ of: r }: { of: HoldingRow }) {
  return (
    <div className={styles.details}>
      {r.name !== null && <p>{r.name}</p>}
      <dl>
        {DETAILS.map((c) => (
          <div key={c}>
            <dt>{HOLDING_COLUMNS[c]}</dt>
            <dd>{holdingCell(r, c)}</dd>
          </div>
        ))}
      </dl>
      {r.has_bars && (
        <Button
          onClick={() => {
            useUiStore.getState().openPage('symbol', r.chart_symbol);
          }}
        >
          Open {r.symbol}’s page
        </Button>
      )}
    </div>
  );
}
