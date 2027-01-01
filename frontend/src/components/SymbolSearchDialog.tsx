import { Search } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useMemo } from 'react';

import { ADDED_GROUP } from '../api/addedSymbols.ts';
import { symbolLine, useSymbols, type SymbolInfo } from '../api/market.ts';
import { isPair, isSynthetic, pairName, parsePair, SYNTHETIC_PREFIX } from '../api/synthetic.ts';
import { MAX_PERIODS } from '../chart/barsByTime.ts';
import { MAX_COMPARE, useChartStore } from '../store/chartStore.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { SearchDialog } from './SearchDialog.tsx';
import { SyntheticBadge } from './SyntheticBadge.tsx';
import { symbolName } from './symbolName.ts';
import { searchSymbols } from './symbolSearch.ts';
import styles from './SymbolSearchDialog.module.css';
import { usePresence } from './usePresence.ts';
import { useWatchlistEditor } from './useWatchlistEditor.ts';
import { addSymbol } from './watchlistEdit.ts';
import { removeFromUniverse } from './addedSymbol.ts';
import { chartPair, openPairSymbol } from './openPairSymbol.ts';

/** A pair the query names that is not saved yet (LP7): picking it saves and opens it. */
const NEW_PAIR = 'new-pair:';

/** The pair the query names (LP7): the saved one, or a new one that picking saves and opens. */
function queryPair(query: string, symbols: readonly SymbolInfo[]): SymbolInfo | null {
  const pair = parsePair(query, symbols);
  if (pair === null) return null;
  const symbol = SYNTHETIC_PREFIX + pairName(pair.a.symbol, pair.b.symbol, pair.op);
  // Saved: shown whichever way the query names its legs (SPX/QQQ or ^GSPC/QQQ).
  const saved = symbols.find((s) => s.symbol === symbol);
  if (saved !== undefined) return saved;
  const sign = pair.op === 'ratio' ? '/' : '−';
  return {
    ...pair.a,
    symbol: NEW_PAIR + symbol,
    display: `${pair.a.display}${pair.op === 'ratio' ? '/' : '-'}${pair.b.display}`,
    name: `${pair.a.name} ${sign} ${pair.b.name} (a new pair)`,
    type: 'synthetic',
    group: 'Pair',
    exchange: 'Pair',
    sector: null,
    industry: null,
    about: null,
    legs: [pair.a.symbol, pair.b.symbol],
  };
}

/** Modal symbol search, for the chart, a comparison, the watchlist or a symbol's page (WV7): type to filter, arrows to move, Enter to pick, Esc to close. */
export function SymbolSearchDialog() {
  const mode = useUiStore((s) =>
    s.modal === 'symbols' ||
    s.modal === 'watchlistAdd' ||
    s.modal === 'compare' ||
    s.modal === 'symbolPage'
      ? s.modal
      : null,
  );
  const paged = useUiStore((s) => s.pageTabs.symbol);
  const compare = useChartStore((s) => s.compare);
  const addCompare = useChartStore((s) => s.addCompare);
  const periodsFull = useChartStore((s) => s.periods.length >= MAX_PERIODS);
  const editor = useWatchlistEditor();
  const seed = useUiStore((s) => s.symbolSeed);
  const closeModal = useUiStore((s) => s.closeModal);
  const openModal = useUiStore((s) => s.openModal);
  const setSymbol = useChartStore((s) => s.setSymbol);
  const current = useChartStore((s) => s.symbol);
  const symbols = useSymbols().data;
  const recentSymbols = useIndicatorPicks((s) => s.recentSymbols);
  const clearRecent = useIndicatorPicks((s) => s.clearRecentSymbols);
  const client = useQueryClient();
  const search = useCallback(
    (query: string) => {
      const pair = queryPair(query, symbols ?? []);
      // An empty query lists the recent symbols first, each once (a list key is its symbol).
      const recent =
        query.trim() === ''
          ? recentSymbols.flatMap((r) => symbols?.find((s) => s.symbol === r) ?? [])
          : [];
      const skip = new Set([pair?.symbol, ...recent.map((s) => s.symbol)]);
      const groups = searchSymbols(symbols ?? [], query)
        .map((g) => ({ label: g.group, items: g.symbols.filter((s) => !skip.has(s.symbol)) }))
        .filter((g) => g.items.length > 0);
      const first = [
        ...(pair === null ? [] : [{ label: 'Pair', items: [pair] }]),
        ...(recent.length === 0 ? [] : [{ label: 'Recent', items: recent }]),
      ];
      return [...first, ...groups];
    },
    [symbols, recentSymbols],
  );
  // Stable while open: a new object every render would reopen the dialog forever.
  const request = useMemo(() => (mode === null ? null : { mode, seed }), [mode, seed]);
  const { shown, attrs, key } = usePresence(request);
  if (shown === null) return null;
  const adding = shown.mode === 'watchlistAdd';
  const comparing = shown.mode === 'compare';
  const paging = shown.mode === 'symbolPage';
  const inList = new Set(editor.active?.sections.flatMap((s) => s.symbols) ?? []);
  const close = () => {
    closeModal(shown.mode);
  };

  return (
    <SearchDialog
      key={key}
      title={
        comparing
          ? 'Compare with'
          : adding
            ? `Add to ${editor.active?.name ?? 'the watchlist'}`
            : paging
              ? 'Open the page of a symbol'
              : 'Symbol search'
      }
      icon={<Search size={16} />}
      guide={
        adding
          ? 'guide-chart#the-watchlist'
          : paging
            ? 'guide-chart#the-page-of-a-symbol'
            : 'guide-chart#symbol-and-compare'
      }
      inputLabel="Symbol"
      listLabel="Matching symbols"
      placeholder="e.g. NVDA, nvidia or AAPL/SPY"
      initialQuery={shown.seed}
      normalize={(query) => query.toUpperCase()}
      attrs={attrs}
      classNames={{ input: styles.input, option: styles.option }}
      search={search}
      itemKey={(info) => info.symbol}
      itemAttrs={(info) => ({
        'aria-current': (
          comparing
            ? compare.includes(info.symbol)
            : adding
              ? inList.has(info.symbol)
              : info.symbol === (paging ? (paged ?? current) : current)
        )
          ? 'true'
          : undefined,
      })}
      renderItem={(info) => (
        <>
          <span className={styles.ticker}>
            {info.display}
            {isSynthetic(info) && <SyntheticBadge />}
          </span>
          <span className={styles.name} title={symbolLine(info) ?? undefined}>
            {info.name}
            {info.sector !== null && <span className={styles.sector}> · {info.sector}</span>}
          </span>
          <span className={styles.exchange}>{info.exchange}</span>
        </>
      )}
      onPick={(info) => {
        const lock = useUiStore.getState().scaleLock;
        const pick = (symbol: string) => {
          if (comparing && lock !== null) {
            // Compare lines start together on the % or indexed scale, which a lock turns off.
            useUiStore.getState().showToast(`No compare: ${lock}`);
          } else if (comparing && compare.length >= MAX_COMPARE) {
            // The dialog opens for an earlier period too, while there is room for one.
            useUiStore
              .getState()
              .showToast(`${String(MAX_COMPARE)} compared symbols at most: remove one first`);
          } else if (comparing) {
            addCompare(symbol);
          } else if (adding) {
            editor.edit((s) => addSymbol(s, symbol));
            useUiStore
              .getState()
              .showToast(`Added ${info.display} to ${editor.active?.name ?? 'the watchlist'}`);
          } else if (paging) {
            useUiStore.getState().openPage('symbol', symbol);
          } else if (isPair(info)) {
            chartPair(symbol);
          } else {
            setSymbol(symbol);
          }
        };
        if (info.symbol.startsWith(NEW_PAIR)) {
          const [a = '', b = ''] = info.legs ?? [];
          // No ticker has a '/': a ratio's display has one, a spread's none.
          openPairSymbol(client, a, b, info.display.includes('/') ? 'ratio' : 'spread')
            .then((saved) => {
              pick(saved.symbol);
            })
            .catch((e: unknown) => {
              useUiStore.getState().showError(e instanceof Error ? e.message : String(e));
            });
        } else {
          pick(info.symbol);
        }
        close();
      }}
      onClose={close}
      footer={(active) =>
        comparing ? (
          <div className={styles.footer}>
            <button
              type="button"
              className={styles.footerButton}
              disabled={periodsFull}
              onClick={() => {
                openModal('period');
              }}
            >
              An earlier period of {symbolName(current)}…
            </button>
          </div>
        ) : (
          shown.mode === 'symbols' && (
            <div data-edits="" className={styles.footer}>
              <button
                type="button"
                className={styles.footerButton}
                onClick={() => {
                  openModal('synthetic', '');
                }}
              >
                New synthetic symbol…
              </button>
              <button
                type="button"
                className={styles.footerButton}
                onClick={() => {
                  openModal('taseSearch', '');
                }}
              >
                Find a Tel Aviv security…
              </button>
              {recentSymbols.length > 0 && (
                <button type="button" className={styles.footerButton} onClick={clearRecent}>
                  Clear recent
                </button>
              )}
              {active?.group === ADDED_GROUP && (
                <button
                  type="button"
                  className={styles.footerButton}
                  onClick={() => {
                    void removeFromUniverse(client, active);
                  }}
                >
                  Remove {active.display}
                </button>
              )}
              {isSynthetic(active) && active !== undefined && (
                <button
                  type="button"
                  className={styles.footerButton}
                  onClick={() => {
                    openModal('synthetic', active.symbol);
                  }}
                >
                  Edit {active.display}…
                </button>
              )}
            </div>
          )
        )
      }
      status={(query, count) =>
        symbols !== undefined && count === 0 ? (
          <>
            No symbol matches “{query.trim()}”. Symbols come from{' '}
            <code>backend/config/universe.toml</code>, or make a synthetic one or find a Tel Aviv
            security below.
          </>
        ) : null
      }
    />
  );
}
