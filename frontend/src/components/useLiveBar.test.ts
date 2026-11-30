import { act, renderHook } from '@testing-library/react';

import type { Bar } from '../api/bars.ts';
import { useLiveStore, type LiveTick } from '../api/live.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { FRESH_S, placeTick, useLiveBar, type LiveBarOptions } from './useLiveBar.ts';

const TEN = Date.parse('2026-11-24T15:00:00Z') / 1000; // 10:00 in New York
const LAST: Bar = { time: TEN, open: 100, high: 101, low: 99, close: 100.5, volume: 10 };
const OPTIONS: LiveBarOptions = { symbol: 'AAPL', interval: '1m', extended: false, enabled: true };

/** Deliver ticks the way the page's stream does. */
class FakeSource {
  static CLOSED = 2;
  static last: FakeSource | null = null;
  readyState = 1;
  private ticks: ((event: { data: string }) => void) | null = null;

  constructor() {
    FakeSource.last = this;
  }

  addEventListener(name: string, handler: (event: { data: string }) => void): void {
    if (name === 'ticks') this.ticks = handler;
  }

  send(...ticks: LiveTick[]): void {
    this.ticks?.({ data: JSON.stringify(ticks) });
  }

  close(): void {
    this.readyState = FakeSource.CLOSED;
  }
}

const tick = (time: number, price: number, extra: Partial<LiveTick> = {}): LiveTick => ({
  symbol: 'AAPL',
  time,
  price,
  regular: true,
  ...extra,
});

async function setup(options: LiveBarOptions = OPTIONS, last: Bar | null = LAST) {
  vi.stubGlobal('EventSource', FakeSource);
  const { useLiveFeed } = await import('../api/live.ts');
  const setLastPrice = vi.fn((price: number) => ({ ...LAST, close: price }));
  const engine = { current: { setLastPrice } as unknown as ChartEngine };
  const refresh = vi.fn();
  const hook = renderHook(
    (props: { last: Bar | null }) => {
      useLiveFeed(['AAPL']);
      return useLiveBar(engine, props.last ?? undefined, options, refresh);
    },
    { initialProps: { last } },
  );
  const source = FakeSource.last;
  if (source === null) throw new Error('no stream was opened');
  return { hook, source, setLastPrice, refresh };
}

beforeEach(() => {
  useLiveStore.setState({ prices: {}, status: null });
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime((TEN + 10) * 1000); // the trades below are happening now
});

afterEach(() => {
  vi.useRealTimers();
});

describe('placing a live trade on the chart', () => {
  it.each([
    ['1m', TEN, TEN + 59.9, { where: 'inside' }],
    ['1m', TEN, TEN + 60, { where: 'after', bars: 1 }],
    ['1m', TEN, TEN + 185, { where: 'after', bars: 3 }],
    ['1m', TEN, TEN - 1, { where: 'out' }], // older than the bar
    ['15m', TEN, TEN + 899, { where: 'inside' }],
    ['4h', TEN, TEN + 4 * 3600, { where: 'after', bars: 1 }],
    ['5s', TEN, TEN + 1, { where: 'out' }], // bars to the second are 15 minutes behind
    ['1D', '2026-11-24', TEN, { where: 'inside' }],
    ['1D', '2026-11-23', TEN, { where: 'out' }], // today's daily bar has not arrived
    ['1W', '2026-11-23', TEN, { where: 'out' }],
  ] as const)('%s bar at %s, trade at %s', (interval, last, at, expected) => {
    expect(placeTick(last, interval, at)).toEqual(expected);
  });
});

describe('the live bar', () => {
  it('moves the last bar with a trade inside it and returns it for the legend', async () => {
    const { hook, source, setLastPrice, refresh } = await setup();
    expect(hook.result.current).toBeNull();
    act(() => {
      source.send(tick(TEN + 5, 101.5), tick(TEN + 6, 102, { symbol: 'NVDA' }));
    });
    expect(setLastPrice).toHaveBeenCalledExactlyOnceWith(101.5);
    expect(hook.result.current).toEqual({ ...LAST, close: 101.5 });
    expect(refresh).not.toHaveBeenCalled();
  });

  it('asks for the newest bars once when a trade is past the last bar', async () => {
    const { hook, source, setLastPrice, refresh } = await setup();
    act(() => {
      source.send(tick(TEN + 61, 102));
      source.send(tick(TEN + 62, 102.1)); // the same new bar: no second request
    });
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(setLastPrice).not.toHaveBeenCalled();
    act(() => {
      source.send(tick(TEN + 121, 102.2)); // a minute later still nothing came: ask again
    });
    expect(refresh).toHaveBeenCalledTimes(2);

    // The answer brought the same bar (Yahoo had nothing newer): not asked again for it.
    hook.rerender({ last: { ...LAST } });
    act(() => {
      source.send(tick(TEN + 122, 102.2));
    });
    expect(refresh).toHaveBeenCalledTimes(2);

    // The new bar arrived: trades move it, and the bar drawn before is forgotten.
    const next = { ...LAST, time: TEN + 120 };
    hook.rerender({ last: next });
    expect(hook.result.current).toBeNull();
    act(() => {
      source.send(tick(TEN + 125, 102.3));
    });
    expect(setLastPrice).toHaveBeenCalledExactlyOnceWith(102.3);
  });

  it('leaves the bar alone for an old trade, as a new page is sent first', async () => {
    const { source, setLastPrice, refresh } = await setup();
    vi.setSystemTime((TEN + FRESH_S + 6) * 1000); // hours later, in effect: the bar is final
    act(() => {
      source.send(tick(TEN + 5, 101.5));
    });
    expect(setLastPrice).not.toHaveBeenCalled();
    expect(refresh).not.toHaveBeenCalled();
    act(() => {
      source.send(tick(TEN + 30, 101.7)); // within the minute: live
    });
    expect(setLastPrice).toHaveBeenCalledExactlyOnceWith(101.7);
  });

  it('keeps extended-hours trades off a regular-hours chart', async () => {
    const regular = await setup();
    act(() => {
      regular.source.send(tick(TEN + 5, 150, { regular: false }));
    });
    expect(regular.setLastPrice).not.toHaveBeenCalled();
    regular.hook.unmount();

    const extended = await setup({ ...OPTIONS, extended: true });
    act(() => {
      extended.source.send(tick(TEN + 5, 150, { regular: false }));
    });
    expect(extended.setLastPrice).toHaveBeenCalledExactlyOnceWith(150);
  });

  it.each([
    ['off (a replay, Heikin Ashi)', { ...OPTIONS, enabled: false }, LAST],
    ['there are no bars', OPTIONS, null],
  ])('does nothing when %s', async (_name, options, last) => {
    const { source, setLastPrice, refresh } = await setup(options, last);
    act(() => {
      source.send(tick(TEN + 5, 101.5), tick(TEN + 65, 102));
    });
    expect(setLastPrice).not.toHaveBeenCalled();
    expect(refresh).not.toHaveBeenCalled();
  });
});
