import { Fragment, useCallback, useMemo, useRef, useState } from 'react';

import {
  symbolLine,
  useSymbols,
  useShownQuotes,
  type Quote,
  type SymbolInfo,
} from '../api/market.ts';
import { useFieldValues, type FieldValues } from '../api/screens.ts';
import { useSymbolNotes } from '../api/symbolNotes.ts';
import { isSynthetic, SYNTHETIC_PREFIX } from '../api/synthetic.ts';
import { DEFAULT_VIEW, type WatchSort } from '../api/watchlists.ts';
import { Explained } from '../explain/Explained.tsx';
import { useQuoteFacts } from '../explain/useQuoteFacts.ts';
import { KINDS } from '../screener/screenValues.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useEquityStore, type EquityKind } from '../store/equityStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { ActionMenu, type MenuItem } from './ActionMenu.tsx';
import { EquityBadge } from './EquityBadge.tsx';
import { HaltBadge } from './HaltBadge.tsx';
import { symbolName } from './symbolName.ts';
import { SymbolNoteBadge } from './SymbolNoteBadge.tsx';
import { SyntheticBadge } from './SyntheticBadge.tsx';
import { usePresence } from './usePresence.ts';
import { useSymbolItems } from './useSymbolItems.ts';
import { useWatchlistEditor } from './useWatchlistEditor.ts';
import { moveSymbol, removeSection, removeSymbol } from './watchlistEdit.ts';
import { WatchlistHeader } from './WatchlistHeader.tsx';
import { WatchlistHeatmap } from './WatchlistHeatmap.tsx';
import { WatchlistKeys } from './WatchlistKeys.tsx';
import { direction, format, formatPrice, formatSigned, inColor } from './formatNumber.ts';
import styles from './RightSidebar.module.css';
import { Sparkline } from './Sparkline.tsx';
import { usePriceFlash } from './usePriceFlash.ts';
import { datesIn } from './calendar.ts';
import { SortHead } from './SortHead.tsx';
import { PickBar } from './PickBar.tsx';
import { PickBox } from './PickBox.tsx';
import rowPicks from './Picks.module.css';
import { useRowPicks } from './useRowPicks.ts';
import own from './Watchlist.module.css';
import {
  columnOf,
  fieldsOf,
  sortedSymbols,
  type ColumnDef,
  type ColumnId,
} from './watchlistColumns.ts';

const DASH = '—';

/** The quotes' cells of one row, the ones `columns` shows, in their order. */
function QuoteCells({
  info,
  quote,
  columns,
}: {
  info: SymbolInfo;
  quote: Quote | undefined;
  columns: readonly ColumnId[];
}) {
  const flash = usePriceFlash(quote?.last ?? null, info.symbol);
  const facts = useQuoteFacts(info, quote);
  if (quote === undefined || quote.error !== null || quote.last === null) {
    const why = quote?.pending ? 'Downloading its history…' : (quote?.error ?? 'No data');
    return columns.map((id) =>
      id === 'spark' ? (
        <td key={id} />
      ) : id === 'last' && quote !== undefined ? (
        <td key={id} className={styles.dash} title={why}>
          {quote.pending ? '…' : DASH}
        </td>
      ) : (
        <td key={id} className={styles.dash}>
          {DASH}
        </td>
      ),
    );
  }
  const tone = styles[direction(quote.change)];
  const last = quote.last; // narrowed for the callback
  return columns.map((id) => {
    switch (id) {
      case 'spark':
        return (
          <td key={id} className={styles.sparkCell}>
            <Sparkline values={quote.spark} />
          </td>
        );
      case 'last':
        return (
          <td
            key={id}
            title={
              quote.stale ? 'Cached value (refresh failed)' : `Close ${datesIn(quote.time ?? '')}`
            }
          >
            <Explained of={facts.last} value={last}>
              <span
                key={flash.tick}
                className={styles.last}
                data-flash={flash.direction ?? undefined}
              >
                {formatPrice(last, info.decimals)}
              </span>
            </Explained>
          </td>
        );
      case 'chg':
        return (
          <td key={id} className={tone}>
            <Explained of={facts.change} value={quote.change}>
              {quote.change === null ? DASH : inColor(formatSigned(quote.change, info.decimals))}
            </Explained>
          </td>
        );
      default:
        return (
          <td key={id} className={tone}>
            <Explained of={facts.percent} value={quote.changePct}>
              {quote.changePct === null
                ? DASH
                : format(quote.changePct, 'percent', { signed: true })}
            </Explained>
          </td>
        );
    }
  });
}

/** A screener field's cell (XY4): its value on the last closed daily bar, or why none. */
function FieldCell({ column, got }: { column: ColumnDef; got: FieldValues | undefined }) {
  if (got === undefined || got.pending) {
    return (
      <td className={styles.dash} title="Computing…">
        …
      </td>
    );
  }
  const value = got.values[column.id];
  const day = got.time === null ? '' : `Last closed bar ${datesIn(got.time)}`;
  const title = [day, got.reason].filter(Boolean).join('\n') || undefined;
  if (value === null || value === undefined) {
    return (
      <td className={styles.dash} title={title}>
        {DASH}
      </td>
    );
  }
  const text =
    typeof value === 'string' || column.kind === null || column.kind === 'label'
      ? String(value)
      : format(value, KINDS[column.kind]);
  return (
    <td className={got.reason === null ? undefined : own.stale} title={title}>
      {text}
    </td>
  );
}

/** Where a right-click opened the row or section menu (a row takes the focus back). */
type MenuAt = { x: number; y: number } & (
  | { kind: 'row'; symbol: string; section: number; row: HTMLElement }
  | { kind: 'section'; section: number }
);

/**
 * The shown watchlist (R6): its sections and symbols, prices from GET /api/quotes. Drag a row
 * to reorder or to another section; right-click a row or a section title for its menu; pick
 * several rows for one action on them (WV3).
 */
export function Watchlist() {
  const activeSymbol = useChartStore((s) => s.symbol);
  const ahead = useWatchlistStore((s) => s.ahead);
  const marked = ahead ?? activeSymbol;
  const replaying = useReplayStore((s) => s.mode !== 'off');
  const setSymbol = useChartStore((s) => s.setSymbol);
  const openModal = useUiStore((s) => s.openModal);
  const notes = useSymbolNotes().data;
  const employer = { espp: useEquityStore((s) => s.espp), rsu: useEquityStore((s) => s.rsu) };
  const setStock = useEquityStore((s) => s.setStock);
  const symbolsQuery = useSymbols();
  const universe = useMemo(
    () => new Map((symbolsQuery.data ?? []).map((info) => [info.symbol, info])),
    [symbolsQuery.data],
  );
  const heatmap = useSettingsStore((s) => s.heatmap);
  const quotesQuery = useShownQuotes();
  const quotes = useMemo(
    () => new Map((quotesQuery.data ?? []).map((q) => [q.symbol, q])),
    [quotesQuery.data],
  );
  const editor = useWatchlistEditor();
  const symbolItems = useSymbolItems();
  const view = editor.active?.view ?? DEFAULT_VIEW;
  const listed = useMemo(
    () => (editor.active?.sections ?? []).flatMap((s) => s.symbols),
    [editor.active?.sections],
  );
  const valuesQuery = useFieldValues(listed, fieldsOf(view.columns));
  const values = useMemo(
    () => new Map((valuesQuery.data ?? []).map((v) => [v.symbol, v])),
    [valuesQuery.data],
  );
  const dragged = useRef<string | null>(null);
  const [menuAt, setMenuAt] = useState<MenuAt | null>(null);
  const menu = usePresence(menuAt);
  const closeMenu = useCallback(
    (restoreFocus: boolean) => {
      if (restoreFocus && menuAt?.kind === 'row') menuAt.row.focus();
      setMenuAt(null);
    },
    [menuAt],
  );

  const sections = editor.active?.sections ?? [];
  // While sorted the order is the sort's: a drag would move nothing the user sees.
  const sorted = view.sort !== null;
  const valueOf = (symbol: string, column: WatchSort['column']) => {
    const quote = quotes.get(symbol);
    switch (column) {
      case 'symbol':
        return symbolName(symbol);
      case 'spark':
        return null;
      case 'last':
        return quote?.last;
      case 'chg':
        return quote?.change;
      case 'chg_pct':
        return quote?.changePct;
      default:
        return values.get(symbol)?.values[column];
    }
  };
  // Each section with its rows as shown (a symbol the universe lacks has none); the flip keys go
  // through them in this order.
  const shown = sections.map((section) => ({
    ...section,
    rows: sortedSymbols(section.symbols, view.sort, valueOf).flatMap((s) => universe.get(s) ?? []),
  }));
  const order = shown.flatMap((section) => section.rows.map((info) => info.symbol));
  const picks = useRowPicks(
    order.map((symbol) => ({ id: symbol, symbol })),
    editor.active?.name ?? '',
  );

  if (symbolsQuery.isPending || editor.query.isPending) {
    return <p className={styles.status}>Loading the watchlist…</p>;
  }
  const error = symbolsQuery.error ?? editor.query.error;
  if (error !== null) {
    return (
      <div className={styles.status} role="alert">
        <p>Could not load the watchlist: {error.message}</p>
        <button
          type="button"
          className={styles.retry}
          onClick={() => {
            void symbolsQuery.refetch();
            void editor.query.refetch();
          }}
        >
          Try again
        </button>
      </div>
    );
  }
  // One Tab stop, the arrows go on from it; in a replay they are off and every row is a stop.
  const stop = order.includes(marked) ? marked : order[0];
  const columns = view.columns.map(columnOf);
  const header = (id: WatchSort['column'], label: string, name: string) => (
    <SortHead
      key={id}
      column={id}
      label={label}
      name={name}
      sort={view.sort}
      onSort={(sort) => {
        editor.setView({ ...view, sort });
      }}
    />
  );
  const drop = (section: number, before: string | null) => {
    const symbol = dragged.current;
    dragged.current = null;
    if (symbol !== null) editor.edit((s) => moveSymbol(s, symbol, section, before));
  };

  const menuItems = (at: MenuAt): MenuItem[] => {
    if (at.kind === 'section') {
      return [
        {
          label: 'Rename section…',
          onSelect: () => {
            useWatchlistStore.setState({ editingSection: at.section });
            openModal('sectionRename');
          },
        },
        ...(sections.length > 1
          ? [
              {
                label: 'Remove section (keeps its symbols)',
                onSelect: () => {
                  editor.edit((s) => removeSection(s, at.section));
                },
              },
            ]
          : []),
      ];
    }
    const display = symbolName(at.symbol);
    const synthetic = isSynthetic(universe.get(at.symbol))
      ? [
          {
            label: `Edit ${display}…`,
            onSelect: () => {
              openModal('synthetic', at.symbol);
            },
          },
          {
            label: `Delete ${display}…`,
            onSelect: () => {
              openModal('syntheticDelete', at.symbol);
            },
          },
        ]
      : [];
    const stock = (kind: EquityKind, name: string): MenuItem =>
      employer[kind] === at.symbol
        ? {
            label: `Clear the ${name} stock`,
            onSelect: () => {
              setStock(kind, null);
            },
          }
        : {
            label: `Set as the ${name} stock`,
            onSelect: () => {
              setStock(kind, at.symbol);
            },
          };
    return [
      ...symbolItems(at.symbol),
      { ...stock('espp', 'ESPP'), divider: true },
      stock('rsu', 'RSU'),
      {
        label: `Remove ${display} from the watchlist`,
        onSelect: () => {
          editor.edit((s) => removeSymbol(s, at.symbol));
        },
      },
      ...sections.flatMap((section, index) =>
        index === at.section
          ? []
          : [
              {
                label: `Move to ${section.title}`,
                onSelect: () => {
                  editor.edit((s) => moveSymbol(s, at.symbol, index, null));
                },
              },
            ],
      ),
      ...synthetic,
    ];
  };

  return (
    <>
      <WatchlistHeader editor={editor} />
      <WatchlistKeys order={order} />
      {editor.readOnly && (
        <p className={styles.status}>
          An account&apos;s holdings, kept in step with the ledger: copy it to change it.
        </p>
      )}
      {quotesQuery.isFetching && (
        <p className={styles.status} role="status">
          {quotesQuery.data ? 'Updating prices…' : 'Loading prices (first run downloads history)…'}
        </p>
      )}
      {sections.every((s) => s.symbols.length === 0) && (
        <p className={styles.status}>This list is empty. Use + to add a symbol.</p>
      )}
      <div className={own.frame}>
        <table
          className={`${styles.table} ${rowPicks.list}`}
          role="grid"
          aria-label={editor.active?.name}
          data-picking={picks.symbols.length > 0 ? '' : undefined}
        >
          <thead>
            <tr>
              {header('symbol', 'Symbol', 'symbol')}
              {columns.map((c) =>
                c.id === 'spark' ? (
                  <th key={c.id} scope="col">
                    <span className="visually-hidden">{c.header}</span>
                  </th>
                ) : (
                  header(c.id, c.header, c.name)
                ),
              )}
            </tr>
          </thead>
          <tbody>
            {shown.map((section, sectionIndex) => (
              <Fragment key={sectionIndex}>
                <tr
                  className={styles.section}
                  onDragOver={(event) => {
                    if (!sorted) event.preventDefault();
                  }}
                  onDrop={() => {
                    drop(sectionIndex, null);
                  }}
                  onContextMenu={(event) => {
                    event.preventDefault();
                    setMenuAt({
                      kind: 'section',
                      section: sectionIndex,
                      x: event.clientX,
                      y: event.clientY,
                    });
                  }}
                >
                  <td colSpan={1 + columns.length}>{section.title}</td>
                </tr>
                {section.rows.map((info) => {
                  const { symbol } = info;
                  return (
                    <tr
                      key={symbol}
                      {...picks.row(symbol)}
                      className={[styles.row, symbol === marked ? styles.active : '']
                        .filter(Boolean)
                        .join(' ')}
                      title={[
                        `${info.name} · ${info.exchange}`,
                        symbolLine(info),
                        sorted ? '(click to chart)' : '(click to chart, drag to move)',
                      ]
                        .filter(Boolean)
                        .join('\n')}
                      data-symbol={symbol}
                      aria-current={symbol === marked ? 'true' : undefined}
                      tabIndex={replaying || symbol === stop ? 0 : -1}
                      draggable={!sorted}
                      onDragStart={() => {
                        dragged.current = symbol;
                      }}
                      onDragOver={(event) => {
                        if (!sorted) event.preventDefault();
                      }}
                      onDrop={() => {
                        drop(sectionIndex, symbol);
                      }}
                      onContextMenu={(event) => {
                        event.preventDefault();
                        setMenuAt({
                          kind: 'row',
                          symbol,
                          section: sectionIndex,
                          row: event.currentTarget,
                          x: event.clientX,
                          y: event.clientY,
                        });
                      }}
                      onClick={() => {
                        setSymbol(symbol);
                      }}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter') {
                          event.preventDefault();
                          setSymbol(symbol);
                        } else if (event.key === ' ' && (event.ctrlKey || event.metaKey)) {
                          event.preventDefault();
                          picks.pick(symbol);
                        }
                      }}
                    >
                      <td className={styles.symbol}>
                        {isSynthetic(info) ? (
                          // The badge stands for the prefix: a long name must not widen the table.
                          <span className={styles.synthetic}>
                            <span className={styles.syntheticName} title={info.display}>
                              {info.display.replace(SYNTHETIC_PREFIX, '')}
                            </span>
                            <SyntheticBadge />
                          </span>
                        ) : (
                          <>
                            {info.display}
                            <HaltBadge symbol={symbol} />
                          </>
                        )}
                        <EquityBadge symbol={symbol} />
                        <SymbolNoteBadge note={notes?.get(symbol)?.note} />
                        <PickBox picks={picks} id={symbol} name={info.display} stop />
                      </td>
                      <QuoteCells
                        info={info}
                        quote={quotes.get(symbol)}
                        columns={view.columns.filter((id) => columnOf(id).kind === null)}
                      />
                      {columns.flatMap((c) =>
                        c.kind === null
                          ? []
                          : [<FieldCell key={c.id} column={c} got={values.get(symbol)} />],
                      )}
                    </tr>
                  );
                })}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      <PickBar picks={picks} />
      {heatmap !== 'off' && (
        <WatchlistHeatmap
          strength={heatmap}
          tiles={sections.flatMap((section) =>
            section.symbols.flatMap((symbol) => {
              const info = universe.get(symbol);
              return info === undefined
                ? []
                : [
                    {
                      symbol,
                      display: info.display,
                      changePct: quotes.get(symbol)?.changePct ?? null,
                    },
                  ];
            }),
          )}
          active={marked}
          onPick={setSymbol}
        />
      )}
      {menu.shown !== null && (
        <ActionMenu
          key={menu.key}
          label={menu.shown.kind === 'row' ? 'Symbol' : 'Section'}
          items={menuItems(menu.shown)}
          attrs={menu.attrs}
          onClose={closeMenu}
          style={{
            position: 'fixed',
            left: menu.shown.x,
            top: menu.shown.y,
            // Taller than a short window: it scrolls.
            maxHeight: '100%',
            overflowY: 'auto',
          }}
        />
      )}
    </>
  );
}
