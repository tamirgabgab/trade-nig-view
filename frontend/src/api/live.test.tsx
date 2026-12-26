import { act, render } from '@testing-library/react';

import {
  LIVE_MAX_AGE_S,
  onTicks,
  parseStatus,
  parseTicks,
  useLiveFeed,
  useLiveStore,
  withLivePrice,
  type LiveTick,
} from './live.ts';
import { FakeEventSource } from '../test/fakeEventSource.ts';
import type { Quote } from './market.ts';

const TEN = Date.parse('2026-11-24T15:00:00Z') / 1000; // 10:00 in New York

const QUOTE: Quote = {
  symbol: 'AAPL',
  time: '2026-11-24',
  last: 190,
  previous: 188,
  previousTime: '2026-11-23',
  source: 'yahoo',
  liveAt: null,
  change: 2,
  changePct: (2 / 188) * 100,
  stale: false,
  error: null,
  pending: false,
  spark: [],
  dayLow: 187,
  dayHigh: 191,
  low52w: 150,
  high52w: 200,
};

const NEW_YORK = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' });
const tick = (price: number, time = TEN, regular = true): LiveTick => ({
  symbol: 'AAPL',
  time,
  price,
  regular,
  day: NEW_YORK.format(new Date(time * 1000)), // the backend's day of a US trade
});

function Feed({ symbols }: { symbols: string[] }) {
  useLiveFeed(symbols);
  return null;
}

beforeEach(() => {
  FakeEventSource.opened = [];
  vi.stubGlobal('EventSource', FakeEventSource);
  useLiveStore.setState({ prices: {}, status: null });
});

describe('live prices', () => {
  it('reads ticks and a status, leaving out what is malformed', () => {
    const good = { symbol: 'AAPL', time: TEN, price: 190.5, regular: true, day: '2026-11-24' };
    expect(parseTicks(JSON.stringify([good, { symbol: 'X' }, 7]))).toEqual([good]);
    expect(parseTicks('{}')).toEqual([]);
    expect(
      parseStatus(JSON.stringify({ state: 'live', detail: '', streamed: ['AAPL'], polled: [] })),
    ).toEqual({ state: 'live', detail: '', streamed: ['AAPL'], polled: [] });
    expect(parseStatus(JSON.stringify({ state: 'weird' }))).toBeNull();
  });

  it('opens one stream for the symbols, in their order, and none without symbols', () => {
    const { rerender, unmount } = render(<Feed symbols={[]} />);
    expect(FakeEventSource.opened).toHaveLength(0);
    rerender(<Feed symbols={['AAPL', 'BRK-B']} />);
    expect(FakeEventSource.opened.map((s) => s.url)).toEqual(['/api/live?symbols=AAPL%2CBRK-B']);
    rerender(<Feed symbols={['AAPL', 'BRK-B']} />); // the same symbols: the same stream
    expect(FakeEventSource.opened).toHaveLength(1);
    unmount();
    expect(FakeEventSource.opened[0]?.readyState).toBe(FakeEventSource.CLOSED);
  });

  it('hands every batch to the chart at once and to the watchlist once a second', () => {
    vi.useFakeTimers();
    try {
      const batches: (readonly LiveTick[])[] = [];
      const off = onTicks((ticks) => batches.push(ticks));
      render(<Feed symbols={['AAPL']} />);
      const source = FakeEventSource.opened[0];
      act(() => {
        source?.emit('ticks', [tick(190)]);
        vi.advanceTimersByTime(0);
      });
      expect(useLiveStore.getState().prices['AAPL']?.price).toBe(190); // the first, at once
      act(() => {
        source?.emit('ticks', [tick(191, TEN + 1)]);
        source?.emit('ticks', [tick(192, TEN + 2)]);
        vi.advanceTimersByTime(500);
      });
      expect(batches.map((b) => b[0]?.price)).toEqual([190, 191, 192]);
      expect(useLiveStore.getState().prices['AAPL']?.price).toBe(190);
      act(() => {
        vi.advanceTimersByTime(500);
      });
      expect(useLiveStore.getState().prices['AAPL']?.price).toBe(192);
      off();
    } finally {
      vi.useRealTimers();
    }
  });

  it('shows the stream status and drops it when the stream ends', () => {
    render(<Feed symbols={['AAPL']} />);
    const source = FakeEventSource.opened[0];
    act(() => {
      source?.emit('status', { state: 'live', detail: '', streamed: ['AAPL'], polled: [] });
    });
    expect(useLiveStore.getState().status?.state).toBe('live');
    act(() => {
      source?.emit('error', null); // the backend went away: the browser tries again
    });
    expect(useLiveStore.getState().status).toMatchObject({ state: 'connecting', streamed: [] });
    act(() => {
      source?.close(); // a 204: the browser gives up
      source?.emit('error', null);
    });
    expect(useLiveStore.getState().status).toBeNull();
  });
});

describe('a quote with a live price', () => {
  it('takes the price and keeps the change against the previous close', () => {
    const live = withLivePrice(QUOTE, tick(192), TEN);
    expect(live.last).toBe(192);
    expect(live.change).toBeCloseTo(4, 10); // against 188
    expect(live.changePct).toBeCloseTo((4 / 188) * 100, 10);
    expect([live.dayLow, live.dayHigh]).toEqual([187, 192]);
  });

  it('measures from the quote itself before the daily bar of the session arrives', () => {
    const yesterday = { ...QUOTE, time: '2026-11-23' };
    const live = withLivePrice(yesterday, tick(192), TEN);
    expect(live.change).toBeCloseTo(2, 10); // against yesterday's close, 190
    expect([live.dayLow, live.dayHigh]).toEqual([null, null]); // today's range is not known
  });

  it.each([
    ['no tick', undefined],
    ['an extended-hours trade', tick(192, TEN, false)],
    ['a trade long before the poll', tick(192, TEN - LIVE_MAX_AGE_S - 1)],
    ['a trade of an earlier session', tick(192, TEN - 86_400)],
  ])('leaves the quote alone for %s', (_name, live) => {
    expect(withLivePrice(QUOTE, live, TEN)).toBe(QUOTE);
  });

  it('leaves a quote without a price alone', () => {
    const empty = { ...QUOTE, last: null };
    expect(withLivePrice(empty, tick(192), TEN)).toBe(empty);
  });
});
