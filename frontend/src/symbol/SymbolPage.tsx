import { Search } from 'lucide-react';
import { useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { activeWatchlist, useShownWatchlists } from '../api/watchlists.ts';
import { Button } from '../components/Button.tsx';
import { PageBackdrop } from '../components/PageBackdrop.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { StepButton } from '../components/StepButton.tsx';
import { symbolName } from '../components/symbolName.ts';
import { findSymbol } from '../components/symbolSearch.ts';
import day from '../day/Day.module.css';
import planner from '../planner/Planner.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { replayedSymbol, useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import type { WallRange } from '../store/wallStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import today from '../today/Today.module.css';
import { SymbolBlocks } from './SymbolBlocks.tsx';
import { SymbolTop } from './SymbolTop.tsx';

const open = (symbol: string) => {
  useUiStore.getState().openPage('symbol', symbol);
};

/** The symbol before or after `symbol` in the open watchlist, in the list's own order. */
function useSteps(symbol: string | undefined) {
  const list = activeWatchlist(
    useShownWatchlists() ?? [],
    useWatchlistStore((s) => s.active),
  );
  const listed = [...new Set(list?.sections.flatMap((s) => s.symbols))];
  const at = symbol === undefined ? -1 : listed.indexOf(symbol);
  return (by: -1 | 1) => {
    if (list === undefined || symbol === undefined) return {};
    if (at === -1) return { title: `Not in ${list.name}, the open watchlist` };
    const to = listed[at + by];
    if (to === undefined)
      return { title: `The ${by === -1 ? 'first' : 'last'} symbol of ${list.name}` };
    return {
      title: `${symbolName(to)}, in ${list.name}`,
      go: () => {
        open(to);
      },
    };
  };
}

/**
 * A page for a symbol (WV7, ADR 0272): what the user holds of it and why, what they did in it,
 * their note, its alerts and what fired, its events and headlines, and at the end the paper
 * accounts and the saved backtests. Every number is another screen's. Its address holds the symbol
 * (`#/symbol/AAPL`), so Back goes to the one before. While a bar replay hides what came after on
 * this symbol, the page waits. Information, not advice.
 */
export function SymbolPage({ className }: { className: string | undefined }) {
  const charted = useChartStore((s) => s.symbol);
  const asked = useUiStore((s) => s.pageTabs.symbol) ?? charted;
  const symbols = useSymbols();
  const info = findSymbol(symbols.data ?? [], asked);
  const replayed = useReplayStore(replayedSymbol);
  const step = useSteps(info?.symbol);
  const [range, setRange] = useState<WallRange>('1Y');

  const actions = (
    <>
      <StepButton label="Previous symbol" {...step(-1)} />
      <Button
        onClick={() => {
          useUiStore.getState().openModal('symbolPage');
        }}
      >
        <Search size={14} aria-hidden /> Change symbol
      </Button>
      <StepButton label="Next symbol" forward {...step(1)} />
    </>
  );

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Symbol">
      <PageHeader title="Symbol" actions={actions} guide="guide-chart#the-page-of-a-symbol" />
      <PageBackdrop>
        <div className={today.body}>
          <Failed error={symbols.error} what="The symbols could not be read" />
          {info === undefined ? (
            symbols.data === undefined ? (
              !symbols.isError && <Skeleton label="Reading the symbol…" />
            ) : (
              <p className={day.note}>
                ChartLab has no symbol {asked}: pick another with Change symbol.
              </p>
            )
          ) : replayed === info.symbol ? (
            <>
              <h2 className={day.name}>{info.display}</h2>
              <p className={day.note}>
                A bar replay of {info.display} is on, and this page would say what came after: it
                waits until the replay ends.
              </p>
              <Button
                onClick={() => {
                  useUiStore.getState().setView('chart');
                }}
              >
                Back to the chart
              </Button>
            </>
          ) : (
            <>
              <SymbolTop info={info} range={range} onRange={setRange} />
              <SymbolBlocks key={info.symbol} info={info} />
            </>
          )}
        </div>
      </PageBackdrop>
    </section>
  );
}
