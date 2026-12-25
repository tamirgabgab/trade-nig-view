import type { ReactNode } from 'react';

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
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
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
import { Failed } from './Failed.tsx';
import { HoldingsMap } from './HoldingsMap.tsx';
import { dayPercent, holdingId, gainMoney, money, unitPrice } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { useTaxKey } from './useTaxKey.ts';
import { Warnings } from './Warnings.tsx';

const COLUMNS = HOLDING_COLUMN_IDS.map((id) => ({ id, name: HOLDING_COLUMNS[id] }));
const VIEWS = [
  { value: 'table', label: 'Table' },
  { value: 'map', label: 'Map' },
] as const;
const COSTS: readonly HoldingColumn[] = ['average_cost', 'cost', 'average_cost_ils', 'cost_ils'];

/** A holding with its numbers of today; null: not known. */
type Row = Omit<LedgerHolding, 'lots'> &
  Record<'price' | 'value' | 'weight' | 'gain' | 'gain_pct' | 'tax', number | null> & {
    account: string;
    lots: number;
    day: { amount: number; base: number } | null;
  };

const sum = (values: readonly (number | null | undefined)[]) =>
  values.reduce<number>((s, v) => s + (v ?? 0), 0);

/** The rows together: the real money (a Model's is not), or a Model's own when nothing else is
 *  shown. What does not add up (a price, a tax alone) is left out. */
function total(all: readonly Row[]): Partial<Record<HoldingColumn, ReactNode>> {
  const real = all.filter((r) => !r.model);
  const rows = real.length > 0 ? real : all;
  const day = {
    amount: sum(rows.map((r) => r.day?.amount)),
    base: sum(rows.map((r) => r.day?.base)),
  };
  const gained = rows.filter((r) => r.gain !== null);
  const gain = sum(gained.map((r) => r.gain));
  const cost = sum(gained.map((r) => r.value)) - gain;
  return {
    day: dayCell(day),
    value: money(sum(rows.map((r) => r.value)), 'ILS'),
    weight: real.length > 0 && format(sum(rows.map((r) => r.weight)), 'percent'),
    gain: <Gain value={gain} text={gainMoney(gain, 'ILS')} />,
    gain_pct: percentCell(cost > 0 ? (100 * gain) / cost : null),
    cost_ils: money(
      rows.some((r) => r.cost_ils === null) ? null : sum(rows.map((r) => r.cost_ils)),
      'ILS',
    ),
  };
}

const percentCell = (v: number | null) => (
  <Gain value={v} text={format(v, 'percent', { signed: true })} />
);
const dayCell = (day: Row['day']) =>
  day === null ? (
    '—'
  ) : (
    <Gain
      value={day.amount}
      text={`${gainMoney(day.amount, 'ILS')} (${format(dayPercent(day), 'percent', { signed: true })})`}
    />
  );

function cell(r: Row, column: HoldingColumn): ReactNode {
  switch (column) {
    case 'units':
      return format(r.units, 'quantity');
    case 'lots':
      return format(r.lots, 'count', { yours: true });
    case 'price':
      return unitPrice(r.price, r.currency);
    case 'average_cost':
    case 'cost':
      return money(r[column], r.currency);
    case 'day':
      return dayCell(r.day);
    case 'weight':
      return format(r.weight, 'percent');
    case 'gain':
      return <Gain value={r.gain} text={gainMoney(r.gain, 'ILS')} />;
    case 'gain_pct':
      return percentCell(r.gain_pct);
    default:
      return money(r[column], 'ILS');
  }
}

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
  const now = new Map(overview?.holdings.map((r) => [holdingId(r), r]));
  const tax = new Map(sold.data?.holdings.map((r) => [holdingId(r), r.tax]));
  const rows: Row[] = holdings.map((h) => {
    const id = holdingId(h);
    const today = now.get(id);
    return {
      ...h,
      account: accountOf?.(h.account_id) ?? '',
      lots: h.lots.length,
      price: today?.price ?? null,
      day: today?.day ?? null,
      value: today?.value ?? null,
      weight: today?.weight_pct ?? null,
      gain: today?.gain ?? null,
      gain_pct: today?.gain_pct ?? null,
      tax: tax.get(id) ?? null,
    };
  });
  const by = view.sort?.column;
  const sorted =
    view.sort === null || by === undefined
      ? rows
      : sortBy(rows, (r) => (by === 'day' ? r.day?.amount : r[by]), !view.sort.descending);
  const sums = total(rows);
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
                      {cell(r, c)}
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
