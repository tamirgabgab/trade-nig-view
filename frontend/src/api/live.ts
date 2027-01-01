/**
 * Live prices (A3, ADR 0060): one event stream per page, `GET /api/live`. A tick is the last
 * price-setting trade of a symbol on IEX, one venue with about 5% of the volume: it moves the
 * chart's forming bar and the watchlist's price, and is never stored. The chart takes every batch
 * as it comes (`onTicks`); the store, which the watchlist reads, takes them at most once a second
 * so the list does not flicker.
 */
import { useEffect } from 'react';
import { create } from 'zustand';

import { isRecord } from './client.ts';
import type { Quote } from './market.ts';

export interface LiveTick {
  symbol: string;
  /** The trade's own time, UTC epoch seconds. */
  time: number;
  price: number;
  /** Inside a regular session (an extended-hours trade moves only an extended-hours chart). */
  regular: boolean;
  /** The session it is of, 'YYYY-MM-DD': New York's date (a coin's: the UTC date, E5). */
  day: string;
}

export interface LiveStatus {
  state: 'connecting' | 'live' | 'error';
  detail: string;
  /** Symbols that come trade by trade, and those read every 5 s. */
  streamed: string[];
  polled: string[];
}

interface LiveState {
  prices: Readonly<Record<string, LiveTick>>;
  /** null: no stream (no Alpaca keys, or nothing to watch). */
  status: LiveStatus | null;
}

export const useLiveStore = create<LiveState>(() => ({ prices: {}, status: null }));

const WATCHLIST_COMMIT_MS = 1000;
/** A tick this much older than the polled quote no longer overrides it. */
export const LIVE_MAX_AGE_S = 15 * 60;

const LOST: LiveStatus = {
  state: 'connecting',
  detail: 'The live prices lost their connection to the backend; trying again',
  streamed: [],
  polled: [],
};

type TickListener = (ticks: readonly LiveTick[]) => void;
const listeners = new Set<TickListener>();

/** Every batch of ticks as it arrives; returns the unsubscribe. */
export function onTicks(listener: TickListener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

const strings = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : [];

export function parseTicks(data: string): LiveTick[] {
  const body: unknown = JSON.parse(data);
  if (!Array.isArray(body)) return [];
  return body.flatMap((item: unknown) =>
    isRecord(item) &&
    typeof item['symbol'] === 'string' &&
    typeof item['time'] === 'number' &&
    typeof item['price'] === 'number' &&
    typeof item['day'] === 'string'
      ? [
          {
            symbol: item['symbol'],
            time: item['time'],
            price: item['price'],
            regular: item['regular'] === true,
            day: item['day'],
          },
        ]
      : [],
  );
}

export function parseStatus(data: string): LiveStatus | null {
  const body: unknown = JSON.parse(data);
  const state = isRecord(body) ? body['state'] : null;
  if (!isRecord(body) || (state !== 'connecting' && state !== 'live' && state !== 'error')) {
    return null;
  }
  return {
    state,
    detail: typeof body['detail'] === 'string' ? body['detail'] : '',
    streamed: strings(body['streamed']),
    polled: strings(body['polled']),
  };
}

/** Open the page's stream for `symbols`, the most important first (none: no stream). */
export function useLiveFeed(symbols: readonly string[]): void {
  const key = symbols.join(',');
  useEffect(() => {
    if (key === '') useLiveStore.setState({ prices: {} }); // with no stream, none of them is live
    if (key === '' || typeof EventSource === 'undefined') return; // jsdom has none
    const source = new EventSource(`/api/live?symbols=${encodeURIComponent(key)}`);
    let pending: Record<string, LiveTick> = {};
    let timer: ReturnType<typeof setTimeout> | null = null;
    let committed = 0;
    const commit = () => {
      timer = null;
      committed = Date.now();
      const fresh = pending;
      pending = {};
      useLiveStore.setState((s) => ({ prices: { ...s.prices, ...fresh } }));
    };
    source.addEventListener('ticks', (event: MessageEvent<string>) => {
      const ticks = parseTicks(event.data);
      for (const tick of ticks) pending[tick.symbol] = tick;
      timer ??= setTimeout(commit, Math.max(0, WATCHLIST_COMMIT_MS - (Date.now() - committed)));
      for (const listener of listeners) listener(ticks);
    });
    source.addEventListener('status', (event: MessageEvent<string>) => {
      useLiveStore.setState({ status: parseStatus(event.data) });
    });
    // A 204 (live prices are off) closes the stream for good; a lost connection is retried by
    // the browser, and until it is back nothing is live.
    source.addEventListener('error', () => {
      useLiveStore.setState({ status: source.readyState === EventSource.CLOSED ? null : LOST });
    });
    return () => {
      if (timer !== null) clearTimeout(timer);
      source.close();
      useLiveStore.setState({ status: null });
    };
  }, [key]);
}

/**
 * The live price that holds for a daily quote whose last bar is of `time` ('YYYY-MM-DD'), polled
 * at `polledSeconds`, with the New York `day` of its trade. Only a regular-session trade counts,
 * no older than `LIVE_MAX_AGE_S` when the quote was polled (the daily bars are refreshed that
 * often), and never one of a session before the quote's.
 */
export function liveTick(
  time: string | null,
  tick: LiveTick | undefined,
  polledSeconds: number,
): { price: number; day: string } | null {
  if (tick === undefined || !tick.regular || polledSeconds - tick.time > LIVE_MAX_AGE_S) {
    return null;
  }
  const { day } = tick;
  return time !== null && day < time ? null : { price: tick.price, day };
}

/**
 * `quote` (daily bars, polled at `polledSeconds`) with a live `tick` as its last price, where it
 * holds (`liveTick`). The change is against the previous close: the quote's own when it is of the
 * tick's session, else its last (the daily bar of the tick's session has not arrived yet, so the
 * day's range is not known either).
 */
export function withLivePrice(
  quote: Quote,
  tick: LiveTick | undefined,
  polledSeconds: number,
): Quote {
  const live = liveTick(quote.time, tick, polledSeconds);
  if (live === null || quote.last === null) return quote;
  const sameDay = quote.time === live.day;
  const [previous, previousTime] =
    sameDay && quote.previous !== null
      ? [quote.previous, quote.previousTime]
      : [quote.last, quote.time];
  const change = live.price - previous;
  return {
    ...quote,
    last: live.price,
    liveAt: tick?.time ?? null,
    previous,
    previousTime,
    change,
    changePct: previous === 0 ? null : (change / previous) * 100,
    dayLow: sameDay && quote.dayLow !== null ? Math.min(quote.dayLow, live.price) : null,
    dayHigh: sameDay && quote.dayHigh !== null ? Math.max(quote.dayHigh, live.price) : null,
  };
}
