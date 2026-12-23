import { describe, expect, it } from 'vitest';

import { LIVE_MAX_AGE_S, type LiveTick } from './live.ts';
import {
  marketDay,
  parseMacro,
  parseOverview,
  withLiveQuote,
  type MarketGroup,
  type StockRow,
} from './markets.ts';

const TEN = Date.parse('2026-11-24T15:00:00Z') / 1000; // 10:00 in New York

const row = (symbol: string, over: Partial<StockRow> = {}): StockRow => ({
  symbol,
  display: symbol,
  name: symbol,
  time: '2026-11-24',
  session: '2026-11-24',
  last: 102,
  previous: 100,
  change: 0.02,
  live: false,
  returns: { '1W': 0.05 },
  sector: 'Information Technology',
  volumeRatio: 1.5,
  spark: [],
  ...over,
});

const NEW_YORK = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' });
const tick = (price: number, time = TEN, regular = true): LiveTick => ({
  symbol: 'AAPL',
  time,
  price,
  regular,
  day: NEW_YORK.format(new Date(time * 1000)), // the backend's day of a US trade
});

describe('withLiveQuote', () => {
  it('measures a trade of the bar’s session from the close before it', () => {
    const live = withLiveQuote(row('AAPL'), tick(103), TEN);
    expect([live.last, live.previous, live.live]).toEqual([103, 100, true]);
    expect(live.change).toBeCloseTo(0.03, 12);
    expect([live.time, live.session]).toEqual(['2026-11-24', '2026-11-24']);
  });

  it('measures a trade of a newer session from the bar’s close, and keeps the bar’s date', () => {
    const yesterday = row('AAPL', { time: '2026-11-23', session: '2026-11-23' });
    const live = withLiveQuote(yesterday, tick(104), TEN);
    expect(live.previous).toBe(102);
    expect(live.change).toBeCloseTo(104 / 102 - 1, 12);
    // Its returns and its volume stay of the bar; only its price and change are of the trade.
    expect([live.time, live.session]).toEqual(['2026-11-23', '2026-11-24']);
  });

  it.each([
    ['no tick', undefined],
    ['an extended-hours trade', tick(103, TEN, false)],
    ['a trade long before the poll', tick(103, TEN - LIVE_MAX_AGE_S - 1)],
  ])('leaves the quote alone for %s', (_name, live) => {
    const quote = row('AAPL');
    expect(withLiveQuote(quote, live, TEN)).toBe(quote);
  });

  it('leaves a quote of a later session alone', () => {
    const tomorrow = row('AAPL', { time: '2026-11-25', session: '2026-11-25' });
    expect(withLiveQuote(tomorrow, tick(103), TEN)).toBe(tomorrow);
  });

  it('has no change without a close before it, and leaves a quote without a price alone', () => {
    expect(withLiveQuote(row('AAPL', { previous: null }), tick(103), TEN).change).toBeNull();
    expect(withLiveQuote(row('AAPL', { previous: 0 }), tick(103), TEN).change).toBeNull();
    const empty = row('AAPL', { last: null });
    expect(withLiveQuote(empty, tick(103), TEN)).toBe(empty);
  });
});

describe('marketDay', () => {
  const group = (market: string, members: StockRow[]): MarketGroup => ({
    name: market,
    market,
    benchmark: null,
    members,
  });

  it('counts each number of the stocks of one day, a market at a time', () => {
    const groups = [
      group('US', [
        row('AAPL'),
        row('MSFT', { change: null }),
        row('JPM', { time: '2026-11-23', session: '2026-11-23' }), // behind
        row('NEW', { time: null, session: null, change: null }), // no bars yet
      ]),
      group('Tel Aviv', [row('TEVA.TA', { time: '2026-11-25', session: '2026-11-25' })]),
    ];
    const us = marketDay(groups, 'US');
    expect([us.held, us.session, us.barDay]).toEqual([3, '2026-11-24', '2026-11-24']);
    expect(us.today.map((r) => r.symbol)).toEqual(['AAPL']);
    expect(us.current.map((r) => r.symbol)).toEqual(['AAPL', 'MSFT']);
    expect(marketDay(groups, 'Tel Aviv').session).toBe('2026-11-25'); // not set against the US
  });

  it('ranks the day of the live trades apart from the bars they have not reached', () => {
    const live = { session: '2026-11-25', live: true };
    const groups = [group('US', [row('AAPL', live), row('MSFT'), row('NVDA', live)])];
    const us = marketDay(groups, 'US');
    expect(us.today.map((r) => r.symbol)).toEqual(['AAPL', 'NVDA']); // MSFT has not traded yet
    expect(us.current.map((r) => r.symbol)).toEqual(['AAPL', 'MSFT', 'NVDA']);
    expect(us.barDay).toBe('2026-11-24');
  });

  it('takes the day at least half its stocks have, not one stock ahead', () => {
    const ahead = { time: '2026-11-25', session: '2026-11-25', live: true };
    const us = marketDay([group('US', [row('AAPL', ahead), row('MSFT'), row('NVDA')])], 'US');
    expect([us.session, us.barDay]).toEqual(['2026-11-24', '2026-11-24']);
    expect(us.today.map((r) => r.symbol)).toEqual(['MSFT', 'NVDA']);
  });
});

describe('parsers', () => {
  it('reads the overview, its session the bar’s until a live trade', () => {
    const quote = {
      symbol: 'SPY',
      display: 'SPY',
      name: 'S&P 500 ETF',
      time: '2026-11-20',
      last: 600,
      previous: 597,
      change: 0.005,
    };
    const body = parseOverview({
      periods: ['1W', '1M'],
      indexes: [{ ...quote, symbol: '^GSPC', spark: [1, 2, 'x'], proxy: quote }],
      groups: [
        {
          name: 'Information Technology',
          market: 'US',
          benchmark: { ...quote, returns: { '1W': 0.01, '1M': null } },
          members: [{ ...quote, returns: {}, sector: 'IT', volume_ratio: 2.5 }],
        },
      ],
      markets: [{ name: 'US', day: '2026-11-20', above50: 50, above200: null }],
      news: { offered: false, day: '2026-11-20', covered: 0, headlines: 0, top: [] },
      missing: [],
      failed: ['XLF'],
    });
    const tile = body.indexes[0];
    expect(tile?.spark).toEqual([1, 2]);
    expect(tile?.proxy?.session).toBe('2026-11-20');
    expect(body.groups[0]?.benchmark?.returns).toEqual({ '1W': 0.01, '1M': null });
    expect(body.groups[0]?.members[0]?.volumeRatio).toBe(2.5);
    expect(body.markets[0]?.above200).toBeNull();
    expect(body.failed).toEqual(['XLF']);
    expect(() => parseOverview({ groups: [] })).toThrow();
  });

  it('reads a stock’s last closes, and none where the answer has none', () => {
    const body = parseOverview({ groups: [{ members: [{ spark: [1, 2, 'x'] }, {}] }], news: {} });
    expect(body.groups[0]?.members.map((m) => m.spark)).toEqual([[1, 2], []]);
  });

  it('reads the macro values, an error in place of one', () => {
    const [rate] = parseMacro([
      {
        id: 'boi_rate',
        name: 'Rate',
        unit: '%',
        time: null,
        value: null,
        previous_time: null,
        previous: null,
        stale: false,
        error: 'down',
      },
    ]);
    expect([rate?.value, rate?.error]).toEqual([null, 'down']);
    expect(() => parseMacro({})).toThrow();
  });
});
