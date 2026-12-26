import {
  useLedgerAccounts,
  useLedgerHoldings,
  useLedgerOverview,
  useLedgerTransactions,
} from '../api/ledger.ts';
import type { SymbolPageQuery } from '../api/symbolPage.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';
import { format } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import day from '../day/Day.module.css';
import planner from '../planner/Planner.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { holdingCell, holdingRows, holdingTotal } from '../portfolio/holdingRows.tsx';
import { holdingId } from '../portfolio/ledgerView.ts';
import portfolio from '../portfolio/Portfolio.module.css';
import { HOLDING_COLUMNS, type HoldingColumn } from '../store/portfolioSettings.ts';
import { useUiStore } from '../store/uiStore.ts';
import { SymbolSold } from './SymbolSold.tsx';

const COLUMNS: readonly HoldingColumn[] = [
  'units',
  'average_cost',
  'cost_ils',
  'value',
  'gain',
  'gain_pct',
];
const ENTRIES: readonly string[] = ['buy', 'opening_lot'];

/** What is held of the symbol, an account a row, by the Holdings tab's own numbers; with nothing
 *  held now, what it made when it was. */
export function SymbolHoldings({ symbol, page }: { symbol: string; page: SymbolPageQuery }) {
  const held = useLedgerHoldings();
  const overview = useLedgerOverview();
  const accounts = useLedgerAccounts();
  const transactions = useLedgerTransactions();
  const rows = holdingRows(
    held.data?.holdings.filter((h) => h.has_bars && h.chart_symbol === symbol) ?? [],
    overview.data,
    (id) => accounts.data?.find((a) => a.id === id)?.name ?? '',
  );
  const real = rows.filter((r) => !r.model);
  const models = new Set(accounts.data?.filter((a) => a.kind === 'model').map((a) => a.id));
  const names = page.data?.names;
  // Its transactions outside a Model; undefined: not known.
  const mine =
    names === undefined || accounts.data === undefined
      ? undefined
      : transactions.data?.filter(
          (t) => names.includes(t.symbol ?? '') && !models.has(t.account_id),
        );
  const sums = holdingTotal(real);
  return (
    <Card
      title="What you hold"
      actions={
        <Button
          size="sm"
          onClick={() => {
            useUiStore.getState().openPage('portfolio', 'holdings');
          }}
        >
          Open the portfolio
        </Button>
      }
    >
      <Failed error={held.error} what="The holdings could not be read" />
      {held.data === undefined ? (
        !held.isError && <Skeleton label="Reading the holdings…" />
      ) : (
        <>
          <Failed error={overview.error} what="Today’s numbers could not be read" />
          {rows.length > 0 && (
            <div className={day.scroll}>
              <table className={planner.table} aria-label="What you hold">
                <thead>
                  <tr>
                    <th scope="col">Account</th>
                    {COLUMNS.map((c) => (
                      <th key={c} scope="col" className={portfolio.num}>
                        {HOLDING_COLUMNS[c]}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={holdingId(r)}>
                      <th scope="row">
                        {r.account} {r.model && <Badge>Model</Badge>}
                      </th>
                      {COLUMNS.map((c) => (
                        <td key={c} className={portfolio.num}>
                          {holdingCell(r, c)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
                {overview.data !== undefined && real.length > 1 && (
                  <tfoot>
                    <tr className={portfolio.total}>
                      <th scope="row">Total</th>
                      {COLUMNS.map((c) => (
                        <td key={c} className={portfolio.num}>
                          {c === 'units'
                            ? format(
                                real.reduce((n, r) => n + r.units, 0),
                                'quantity',
                              )
                            : sums[c]}
                        </td>
                      ))}
                    </tr>
                  </tfoot>
                )}
              </table>
            </div>
          )}
          {real.length === 0 &&
            (names === undefined || mine === undefined ? (
              page.isError || transactions.isError || accounts.isError ? (
                <p className={day.note}>Not held. Whether it was before could not be read.</p>
              ) : (
                <Skeleton label="Reading whether it was held…" />
              )
            ) : mine.some((t) => ENTRIES.includes(t.kind)) ? (
              <SymbolSold
                names={names}
                ahead={mine.some((t) => t.kind === 'sell' && t.day > localToday())}
              />
            ) : (
              <p className={day.note}>Not held.</p>
            ))}
        </>
      )}
    </Card>
  );
}
