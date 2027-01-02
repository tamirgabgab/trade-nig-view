import {
  useLedgerIfSold,
  useLedgerOverview,
  type LedgerAccount,
  type LedgerHolding,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { toggledColumn } from '../components/columns.ts';
import { ColumnsMenu } from '../components/ColumnsMenu.tsx';
import { PickBar } from '../components/PickBar.tsx';
import { PickBox } from '../components/PickBox.tsx';
import rowPicks from '../components/Picks.module.css';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { SortHead } from '../components/SortHead.tsx';
import { SymbolButton } from '../components/SymbolButton.tsx';
import { useRowPicks } from '../components/useRowPicks.ts';
import { WallButton } from '../components/WallButton.tsx';
import planner from '../planner/Planner.module.css';
import { sortBy } from '../screener/screenValues.ts';
import {
  HOLDING_COLUMN_IDS,
  HOLDING_COLUMNS,
  PORTFOLIO_DEFAULTS,
  type HoldingColumn,
  type HoldingSort,
  type HoldingsView,
} from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import type { WallSource } from '../store/wallStore.ts';
import { ExportButtons } from './ExportButtons.tsx';
import { Failed } from './Failed.tsx';
import { holdingCell, holdingRows, holdingTotal } from './holdingRows.tsx';
import { HoldingsMap } from './HoldingsMap.tsx';
import { holdingsTable } from './ledgerTables.ts';
import { holdingId } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { useTaxKey } from './useTaxKey.ts';
import { Warnings } from './Warnings.tsx';

const COLUMNS = HOLDING_COLUMN_IDS.map((id) => ({ id, name: HOLDING_COLUMNS[id] }));
const VIEWS = [
  { value: 'table', label: 'Table' },
  { value: 'map', label: 'Map' },
] as const;
const COSTS: readonly HoldingColumn[] = ['average_cost', 'cost', 'average_cost_ils', 'cost_ils'];

/**
 * The holdings as a table (QW4, ADR 0253): the columns chosen in its menu, sorted by a click on a
 * header, and a total, its rows picked for one action on several (WV3); or as a map (QW5); all kept in the settings. The numbers of today are
 * `/api/ledger/overview`'s; the tax if sold is asked for only while its column shows.
 */
export function HoldingsTable({
  holdings,
  accounts,
  accountOf,
  warnings,
  onPrices,
}: {
  holdings: readonly LedgerHolding[];
  /** The accounts shown: the map has their cash too. */
  accounts: readonly LedgerAccount[];
  /** The account's name, in a column of its own; null: one account is shown, with no column. */
  accountOf: ((id: number) => string) | null;
  warnings: readonly string[];
  onPrices: (h: Pick<LedgerHolding, 'symbol' | 'currency'>) => void;
}) {
  const portfolio = useSettingsStore((s) => s.portfolio);
  const set = useSettingsStore((s) => s.set);
  const view = portfolio.holdings;
  const setView = (next: HoldingsView) => {
    set({ portfolio: { ...portfolio, holdings: next } });
  };
  const overview = useLedgerOverview().data;
  const mapped = view.view === 'map' && overview !== undefined;
  const taxed = !mapped && view.columns.includes('tax');
  const sold = useLedgerIfSold(useTaxKey(), taxed);
  const rows = holdingRows(holdings, overview, accountOf, sold.data);
  const by = view.sort?.column;
  const sorted =
    view.sort === null || by === undefined
      ? rows
      : sortBy(rows, (r) => (by === 'day' ? r.day?.amount : r[by]), !view.sort.descending);
  const sums = holdingTotal(rows);
  // Picked by the holding (two accounts may hold one symbol); one with no bars has no chart symbol.
  const picks = useRowPicks(
    sorted.filter((r) => r.has_bars).map((r) => ({ id: holdingId(r), symbol: r.chart_symbol })),
    accounts.map((a) => a.id).join(),
  );
  /** What is shown here: every real account's, one account's list (XY16) or, a Model's being in
   *  neither, the symbols. */
  const wallSource = (): WallSource => {
    const name = accountOf === null ? `Holdings: ${accounts[0]?.name ?? ''}` : null;
    if (rows.some((r) => r.model)) {
      const symbols = rows.filter((r) => r.has_bars).map((r) => r.chart_symbol);
      return { kind: 'symbols', name: name ?? 'Holdings, with Models', symbols };
    }
    return name === null ? { kind: 'holdings' } : { kind: 'watchlist', name };
  };
  const head = (column: HoldingSort['column'], label: string, className?: string) => (
    <SortHead
      key={column}
      column={column}
      label={label}
      className={className}
      sort={view.sort}
      onSort={(sort) => {
        setView({ ...view, sort });
      }}
    />
  );
  return (
    <section className={styles.section} aria-label="Holdings">
      <div className={styles.headingRow}>
        <h2 className={styles.heading}>Holdings</h2>
        <div className={styles.headingTools}>
          <WallButton source={wallSource()} disabled={!holdings.some((h) => h.has_bars)} />
          <SegmentedControl
            label="Holdings as"
            options={VIEWS}
            value={view.view}
            onChange={(next) => {
              setView({ ...view, view: next });
            }}
          />
          {!mapped && holdings.length > 0 && (
            <ExportButtons
              name="Holdings"
              file={['holdings', accounts.length === 1 ? (accounts[0]?.name ?? null) : null]}
              table={() =>
                holdingsTable(
                  sorted,
                  view.columns,
                  (id) => accounts.find((a) => a.id === id)?.name ?? '',
                )
              }
            />
          )}
          {!mapped && (
            <ColumnsMenu
              label="Holdings columns"
              columns={COLUMNS}
              shown={view.columns}
              onToggle={(id) => {
                setView({ ...view, ...toggledColumn(HOLDING_COLUMN_IDS, view, id) });
              }}
              onReset={() => {
                setView(PORTFOLIO_DEFAULTS.holdings);
              }}
            />
          )}
        </div>
      </div>
      {!mapped && COSTS.some((c) => view.columns.includes(c)) && (
        <p className={styles.note}>
          Cost is first in, first out, with the buy commissions, in shekels at the rate of each
          lot’s day.
        </p>
      )}
      {taxed && (
        <p className={styles.note}>
          Tax if sold is what selling that holding alone today would add to this year’s tax (below
          0: would save); Net worth has it for all of them together.
        </p>
      )}
      {/* Net worth reads it too, so its error can be there with the column hidden. */}
      <Failed error={taxed ? sold.error : null} what="Tax if sold" />
      <Warnings of={taxed ? [...warnings, ...(sold.data?.warnings ?? [])] : warnings} />
      {holdings.length === 0 ? (
        <p className={styles.note}>Nothing is held here: add a transaction or import a CSV.</p>
      ) : mapped ? (
        <HoldingsMap rows={rows} overview={overview} accounts={accounts} onPrices={onPrices} />
      ) : (
        <div className={styles.preview}>
          <table
            className={`${planner.table} ${rowPicks.list}`}
            aria-label="Holdings"
            data-picking={picks.symbols.length > 0 ? '' : undefined}
          >
            <thead>
              <tr>
                {head('symbol', 'Symbol')}
                {accountOf !== null && head('account', 'Account')}
                {view.columns.map((c) => head(c, HOLDING_COLUMNS[c], styles.num))}
                <td />
              </tr>
            </thead>
            <tbody>
              {sorted.map((r) => (
                <tr key={holdingId(r)} {...(r.has_bars && picks.row(holdingId(r)))}>
                  <td title={r.name ?? undefined}>
                    {r.has_bars ? (
                      <>
                        <SymbolButton symbol={r.chart_symbol} text={r.symbol} />
                        <PickBox
                          picks={picks}
                          id={holdingId(r)}
                          name={accountOf === null ? r.symbol : `${r.symbol}, ${r.account}`}
                        />
                      </>
                    ) : (
                      <>
                        {r.symbol}{' '}
                        <Badge title="Outside the universe: no bars; its value uses your prices">
                          No bars
                        </Badge>{' '}
                        <Button
                          size="sm"
                          aria-label={`Prices of ${r.symbol}`}
                          onClick={() => {
                            onPrices(r);
                          }}
                        >
                          Prices
                        </Button>
                      </>
                    )}
                  </td>
                  {accountOf !== null && <td>{r.account}</td>}
                  {view.columns.map((c) => (
                    <td key={c} className={styles.num}>
                      {holdingCell(r, c)}
                    </td>
                  ))}
                  <td>
                    {!r.model && (
                      <Button
                        size="sm"
                        aria-label={`Simulate sale of ${r.symbol}`}
                        onClick={() => {
                          useUiStore
                            .getState()
                            .openSale({ symbol: r.chart_symbol, row: holdingId(r) });
                        }}
                      >
                        Simulate sale
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
            {overview !== undefined && (
              <tfoot>
                <tr className={styles.total}>
                  <th scope="row">Total</th>
                  {accountOf !== null && <td />}
                  {view.columns.map((c) => (
                    <td key={c} className={styles.num}>
                      {sums[c]}
                    </td>
                  ))}
                  <td />
                </tr>
              </tfoot>
            )}
          </table>
        </div>
      )}
      {!mapped && <PickBar picks={picks} />}
    </section>
  );
}
