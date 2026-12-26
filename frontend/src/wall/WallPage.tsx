import { LayoutGrid } from 'lucide-react';
import { useMemo } from 'react';

import { useLedgerHoldings } from '../api/ledger.ts';
import { useQuotes, useSymbols } from '../api/market.ts';
import { useWallNumbers } from '../api/wall.ts';
import { Button } from '../components/Button.tsx';
import { format } from '../components/formatNumber.ts';
import { PageEmpty } from '../components/PageEmpty.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { PickBar } from '../components/PickBar.tsx';
import rowPicks from '../components/Picks.module.css';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useRowPicks } from '../components/useRowPicks.ts';
import planner from '../planner/Planner.module.css';
import { sortBy } from '../screener/screenValues.ts';
import { useChartStore } from '../store/chartStore.ts';
import { replayedSymbol, useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  useWallStore,
  WALL_RANGES,
  WALL_SIZES,
  type WallSort,
  type WallSource,
  type WallState,
} from '../store/wallStore.ts';
import { MOST, sourceKey, useWallList } from './useWallList.ts';
import styles from './Wall.module.css';
import { WallCard } from './WallCard.tsx';
import { averageCosts, commonScale } from './wallView.ts';

const SIZES = { small: 'Small', medium: 'Medium', large: 'Large' } as const;

/** The daily chart: what the card shows. */
function openOnChart(symbol: string) {
  const chart = useChartStore.getState();
  chart.setSymbol(symbol);
  chart.setInterval('1D');
  useUiStore.getState().setView('chart');
}

/** What an empty list says, and where it is filled. */
function emptyOf(source: WallSource): { text: string; label: string; go: () => void } {
  const ui = useUiStore.getState();
  switch (source.kind) {
    case 'screener':
      return {
        text: 'The Screener has no result yet: run a screen, and its symbols are here.',
        label: 'Open screener',
        go: () => {
          ui.setView('screener');
        },
      };
    case 'holdings':
      return {
        text: 'No real account holds a symbol with bars.',
        label: 'Open portfolio',
        go: () => {
          ui.setView('portfolio');
        },
      };
    case 'movers':
      return {
        text: 'No stock moved that way.',
        label: 'Open markets',
        go: () => {
          ui.setView('markets');
        },
      };
    default:
      return {
        text: 'This list has no symbols: add some on the chart’s Watchlist tab.',
        label: 'Open chart',
        go: () => {
          ui.setView('chart');
        },
      };
  }
}

/**
 * The wall of charts (WV4, ADR 0267): every symbol of a list as a small chart of its daily bars.
 * The cards on the screen ask for their charts together, in one request; a sort by the range's
 * change and Same scale read the numbers of the whole list, so nothing moves while scrolling.
 */
export function WallPage({ className }: { className: string | undefined }) {
  const { source: wanted, range, size, sort, sameScale } = useWallStore();
  const set = (patch: Partial<WallState>) => {
    useWallStore.setState(patch);
  };
  const { source, options, label, symbols, total, error } = useWallList(wanted);
  const listed = useMemo(() => symbols ?? [], [symbols]);
  const universe = useSymbols().data;
  const infos = useMemo(() => new Map(universe?.map((s) => [s.symbol, s])), [universe]);
  const quotes = useQuotes(listed);
  const quoteOf = new Map(quotes.data?.map((q) => [q.symbol, q]));
  const replayed = useReplayStore(replayedSymbol); // its card waits: its numbers are not used
  const whole = useWallNumbers(
    useMemo(() => listed.filter((s) => s !== replayed), [listed, replayed]),
    range,
    sameScale || sort === 'range',
  );
  const numbers = whole.data;
  const scale = sameScale ? commonScale(numbers ?? []) : null;
  // The cost line would say an amount of the user's.
  const amountsHidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const holdings = useLedgerHoldings().data?.holdings;
  const costs = amountsHidden
    ? new Map<string, number>()
    : averageCosts(holdings ?? [], (s) => infos.get(s)?.currency);

  // By the polled prices, not each trade: a card does not move from under the pointer.
  const changes = new Map(numbers?.map((c) => [c.symbol, c.change ?? null]));
  const order =
    sort === 'list'
      ? listed
      : sort === 'name'
        ? sortBy(listed, symbolName, true)
        : sortBy(
            listed,
            (s) => (sort === 'day' ? quoteOf.get(s)?.changePct : changes.get(s)),
            false,
          );
  const picks = useRowPicks(
    order.map((symbol) => ({ id: symbol, symbol })),
    sourceKey(source),
  );
  const sorts: [WallSort, string][] = [
    ['list', 'List order'],
    ['day', 'Change today'],
    ['range', `Change over ${range}`],
    ['name', 'Name'],
  ];
  const empty = emptyOf(source);

  const actions = (
    <>
      <select
        aria-label="List"
        title="The list on the wall"
        value={sourceKey(source)}
        onChange={(e) => {
          const picked = options.find((o) => sourceKey(o.source) === e.target.value);
          if (picked) set({ source: picked.source });
        }}
      >
        {[...new Set(options.map((o) => o.group))].map((group) => (
          <optgroup key={group} label={group}>
            {options
              .filter((o) => o.group === group)
              .map((o) => (
                <option key={sourceKey(o.source)} value={sourceKey(o.source)}>
                  {o.label}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
      <SegmentedControl
        label="Range"
        options={WALL_RANGES.map((value) => ({ value, label: value }))}
        value={range}
        onChange={(next) => {
          set({ range: next });
        }}
      />
      <select
        aria-label="Sort"
        value={sort}
        onChange={(e) => {
          set({ sort: e.target.value as WallSort });
        }}
      >
        {sorts.map(([id, name]) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </select>
      <Button
        aria-pressed={sameScale}
        title="Draw every chart in percent on one scale; off: each fills its card"
        onClick={() => {
          set({ sameScale: !sameScale });
        }}
      >
        Same scale
      </Button>
      <SegmentedControl
        label="Card size"
        options={WALL_SIZES.map((value) => ({ value, label: SIZES[value] }))}
        value={size}
        onChange={(next) => {
          set({ size: next });
        }}
      />
    </>
  );

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Wall">
      <PageHeader title="Wall" actions={actions} guide="guide-chart#the-wall" />
      <div className={styles.page} data-wall-scroll="">
        {error !== null ? (
          <p className={planner.error} role="alert">
            Could not read this list: {error.message}
          </p>
        ) : symbols === undefined ? (
          <p className={planner.note} role="status">
            Loading the list…
          </p>
        ) : symbols.length === 0 ? (
          <PageEmpty
            icon={<LayoutGrid size={28} />}
            action={{ label: empty.label, onClick: empty.go }}
          >
            {empty.text}
          </PageEmpty>
        ) : (
          <>
            {whole.error !== null && (
              <p className={planner.error} role="alert">
                Could not read the whole list for its order and scale: {whole.error.message}
              </p>
            )}
            {total > MOST && (
              <p className={planner.note}>
                The first {format(MOST, 'count')} of its {format(total, 'count')} symbols.
              </p>
            )}
            <ul
              className={`${styles.wall} ${rowPicks.cards}`}
              data-size={size}
              data-picking={picks.symbols.length > 0 ? '' : undefined}
              aria-label={`Charts: ${label}`}
            >
              {order.map((symbol) => (
                <WallCard
                  key={symbol}
                  symbol={symbol}
                  info={infos.get(symbol)}
                  quote={quoteOf.get(symbol)}
                  polledAt={quotes.dataUpdatedAt}
                  range={range}
                  common={sameScale}
                  scale={scale}
                  cost={costs.get(symbol)}
                  picks={picks}
                  onOpen={openOnChart}
                />
              ))}
            </ul>
            <p className={planner.note}>
              Daily bars with dividends reinvested. Values of the past, not advice.
            </p>
          </>
        )}
        <PickBar picks={picks} />
      </div>
    </section>
  );
}
