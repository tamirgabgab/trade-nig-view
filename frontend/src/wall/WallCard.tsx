import { useRef } from 'react';

import { useLiveStore, withLivePrice } from '../api/live.ts';
import type { Quote, SymbolInfo } from '../api/market.ts';
import { useWallChart } from '../api/wall.ts';
import { formatDay } from '../components/calendar.ts';
import { format, formatPrice } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { PickBox } from '../components/PickBox.tsx';
import { symbolName } from '../components/symbolName.ts';
import type { RowPicks } from '../components/useRowPicks.ts';
import { signedPercent } from '../research/format.ts';
import { replayedSymbol, useReplayStore } from '../store/replayStore.ts';
import type { WallRange } from '../store/wallStore.ts';
import { useNear } from './useNear.ts';
import styles from './Wall.module.css';
import { WallDrawing } from './WallDrawing.tsx';
import { spanOf, type Span } from './wallView.ts';

/**
 * One symbol on the wall (WV4): its name, price and today's change (live where streamed), its
 * change over the range, and its chart, which is asked for and drawn only near the screen. A
 * click charts it; Ctrl+click, Shift+click or the checkbox pick it (WV3).
 */
export function WallCard({
  symbol,
  info,
  quote: polled,
  polledAt,
  range,
  common,
  scale,
  cost,
  picks,
  onOpen,
}: {
  symbol: string;
  info: SymbolInfo | undefined;
  quote: Quote | undefined;
  /** When `quote` was read, in ms: a live price holds against it. */
  polledAt: number;
  range: WallRange;
  /** One scale for every card; `scale` is null until it is known. */
  common: boolean;
  scale: Span | null;
  cost: number | undefined;
  picks: RowPicks;
  onOpen: (symbol: string) => void;
}) {
  const ref = useRef<HTMLLIElement>(null);
  const near = useNear(ref);
  // A bar replay of this symbol hides the bars this card would draw (WV9).
  const replayed = useReplayStore(replayedSymbol) === symbol;
  const read = useWallChart(symbol, range, near && !replayed);
  const chart = replayed ? undefined : read.data;
  const tick = useLiveStore((s) => s.prices[symbol]);
  const quote = polled && withLivePrice(polled, tick, polledAt / 1000);
  const last = quote?.last ?? null;
  // From the price shown, so the two numbers of the card agree while it is live.
  const change =
    chart?.change == null || chart.base == null || last === null ? null : last / chart.base - 1;
  const span = chart === undefined || (common && scale === null) ? null : spanOf(chart, scale);
  const name = symbolName(symbol);
  const missing = replayed
    ? 'Its chart waits until the bar replay ends.'
    : chart === undefined
      ? (read.error?.message ?? null)
      : chart.pending
        ? 'Downloading its history…'
        : (chart.error ??
          (common && chart.low != null && chart.low <= 0
            ? 'Its price is not above zero: it has no percent.'
            : null));

  return (
    <li ref={ref} className={styles.card} {...picks.row(symbol)}>
      <button
        type="button"
        className={styles.open}
        data-symbol-menu={symbol}
        onClick={() => {
          onOpen(symbol);
        }}
      >
        <span className={styles.head}>
          <strong className={styles.symbol}>{name}</strong>
          <span>{last === null ? '—' : formatPrice(last, info?.decimals ?? 2)}</span>
          <span className={styles.change}>
            <span className="visually-hidden">Today </span>
            <Gain
              value={quote?.changePct}
              text={format(quote?.changePct, 'percent', { signed: true })}
            />
          </span>
        </span>
        <span className={styles.head}>
          <span className={styles.name}>{info?.name ?? ''}</span>
          {chart?.since != null ? (
            <span className={styles.muted}>Since {formatDay(chart.since)}</span>
          ) : (
            <span className={styles.change}>
              <span className={styles.muted}>{range} </span>
              <Gain value={change} text={signedPercent(change)} />
            </span>
          )}
        </span>
        {near && chart !== undefined && span !== null && (
          <WallDrawing chart={chart} span={span} common={common} cost={cost} />
        )}
        {missing !== null && <span className={styles.missing}>{missing}</span>}
        {cost !== undefined && last !== null && (
          <span className="visually-hidden">
            {last >= cost ? 'Above' : 'Below'} your average cost
          </span>
        )}
      </button>
      <PickBox picks={picks} id={symbol} name={name} />
    </li>
  );
}
