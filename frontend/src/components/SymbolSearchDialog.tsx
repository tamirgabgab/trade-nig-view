import { Search } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useMemo } from 'react';

import { symbolLine, useSymbols, type SymbolInfo } from '../api/market.ts';
import { isPair, isSynthetic, pairName, parsePair, SYNTHETIC_PREFIX } from '../api/synthetic.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { SearchDialog } from './SearchDialog.tsx';
import { SyntheticBadge } from './SyntheticBadge.tsx';
import { searchSymbols } from './symbolSearch.ts';
import styles from './SymbolSearchDialog.module.css';
import { usePresence } from './usePresence.ts';
import { useWatchlistEditor } from './useWatchlistEditor.ts';
import { addSymbol } from './watchlistEdit.ts';
import { chartPair, openPairSymbol } from './openPairSymbol.ts';

/** A pair the query names that is not saved yet (LP7): picking it saves and opens it. */
const NEW_PAIR = 'new-pair:';

function newPair(query: string, symbols: readonly SymbolInfo[]): SymbolInfo | null {
  const pair = parsePair(query, symbols);
  if (pair === null) return null;
  const symbol = SYNTHETIC_PREFIX + pairName(pair.a.symbol, pair.b.symbol, pair.op);
  if (symbols.some((s) => s.symbol === symbol)) return null; // saved: listed as it is
  const sign = pair.op === 'ratio' ? '/' : '−';
  return {
    ...pair.a,
    symbol: NEW_PAIR + JSON.stringify([pair.a.symbol, pair.b.symbol, pair.op]),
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

/** Modal symbol search: type to filter, arrows to move, Enter to pick, Esc to close. */
export function SymbolSearchDialog() {
  const mode = useUiStore((s) =>
    s.modal === 'symbols' || s.modal === 'watchlistAdd' || s.modal === 'compare' ? s.modal : null,
  );
  const compare = useChartStore((s) => s.compare);
  const addCompare = useChartStore((s) => s.addCompare);
  const editor = useWatchlistEditor();
  const seed = useUiStore((s) => s.symbolSeed);
  const closeModal = useUiStore((s) => s.closeModal);
  const openModal = useUiStore((s) => s.openModal);
  const setSymbol = useChartStore((s) => s.setSymbol);
  const current = useChartStore((s) => s.symbol);
  const symbols = useSymbols().data;
  const client = useQueryClient();
  const search = useCallback(
    (query: string) => {
      const groups = searchSymbols(symbols ?? [], query).map((g) => ({
        label: g.group,
        items: g.symbols,
      }));
      const pair = newPair(query, symbols ?? []);
      return pair === null ? groups : [{ label: 'Pair', items: [pair] }, ...groups];
    },
    [symbols],
  );
  // Stable while open: a new object every render would reopen the dialog forever.
  const request = useMemo(() => (mode === null ? null : { mode, seed }), [mode, seed]);
  const { shown, attrs, key } = usePresence(request);
  if (shown === null) return null;
  const adding = shown.mode === 'watchlistAdd';
  const comparing = shown.mode === 'compare';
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
            : 'Symbol search'
      }
      icon={<Search size={16} />}
      guide={adding ? 'guide-chart#the-watchlist' : 'guide-chart#symbol-and-compare'}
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
              : info.symbol === current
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
        const pick = (symbol: string) => {
          if (comparing) addCompare(symbol);
          else if (adding) editor.edit((s) => addSymbol(s, symbol));
          else chartPair(symbol);
        };
        if (info.symbol.startsWith(NEW_PAIR)) {
          const [a = '', b = '', op] = JSON.parse(info.symbol.slice(NEW_PAIR.length)) as string[];
          openPairSymbol(client, a, b, op === 'spread' ? 'spread' : 'ratio')
            .then((saved) => {
              pick(saved.symbol);
            })
            .catch((e: unknown) => {
              useUiStore.getState().showToast(e instanceof Error ? e.message : String(e));
            });
        } else if (comparing) {
          addCompare(info.symbol);
        } else if (adding) {
          editor.edit((s) => addSymbol(s, info.symbol));
          useUiStore
            .getState()
            .showToast(`Added ${info.display} to ${editor.active?.name ?? 'the watchlist'}`);
        } else if (isPair(info)) {
          chartPair(info.symbol);
        } else {
          setSymbol(info.symbol);
        }
        close();
      }}
      onClose={close}
      footer={(active) =>
        shown.mode === 'symbols' && (
          <div className={styles.footer}>
            <button
              type="button"
              className={styles.footerButton}
              onClick={() => {
                openModal('synthetic', '');
              }}
            >
              New synthetic symbol…
            </button>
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
      }
      status={(query, count) =>
        symbols !== undefined && count === 0 ? (
          <>
            No symbol matches “{query.trim()}”. Symbols come from{' '}
            <code>backend/config/universe.toml</code>, or make a synthetic one below.
          </>
        ) : null
      }
    />
  );
}
