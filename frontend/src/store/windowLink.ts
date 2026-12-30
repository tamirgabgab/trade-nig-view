import { create } from 'zustand';

import type { Interval } from '../api/bars.ts';
import type { Span } from '../chart/syncTime.ts';
import { useChartStore } from './chartStore.ts';
import type { IndicatorInstance } from './indicatorStore.ts';
import type { SidebarTab } from './uiStore.ts';

/**
 * The windows of the app on one browser talk over a BroadcastChannel (DH7, ADR 0297): what the main
 * window's chart shows, the time under its crosshair, a symbol clicked in a page's window, a symbol
 * whose drawings were saved, and that the settings or the ledger changed, which each window then
 * reads again itself (DH9). No amount and no holding is said.
 *
 * The main window holds a Web Lock for as long as it is open, so the others learn that it closed,
 * however it did. Of several, the first opened is the main one, and the next takes over from it.
 */

/** Where on the chart to go: an interval, a day or a bar of it, a side panel's tab, and the
 *  indicators to add when they are not there. */
export interface ChartPlace {
  interval?: Interval;
  day?: string;
  bar?: number;
  tab?: SidebarTab;
  indicators?: Pick<IndicatorInstance, 'id' | 'params' | 'interval'>[];
}
export type Message =
  | { kind: 'ask' }
  | { kind: 'main'; symbol: string; interval: Interval }
  | { kind: 'hover'; span: Span | null }
  | { kind: 'chart'; symbol: string; place: ChartPlace }
  | { kind: 'drawings'; symbol: string }
  | { kind: 'settings' }
  | { kind: 'ledger' };

/** What the main window's chart shows; null: none is open. The main window's own is null too. */
export const useMainWindow = create<{ main: { symbol: string; interval: Interval } | null }>()(
  () => ({ main: null }),
);

const CHANNEL = 'chartlab.windows';
const MAIN = 'chartlab-main';

let leads = false;
/** This is the main window, which the others follow. */
export const isLeading = (): boolean => leads;

let channel: BroadcastChannel | null = null;
const listeners = new Set<(message: Message) => void>();

export function post(message: Message): void {
  channel?.postMessage(message);
}

/** Hears the other windows (never this one's own messages); returns the stop. */
export function listen(hear: (message: Message) => void): () => void {
  if (typeof BroadcastChannel === 'undefined') return () => undefined;
  if (channel === null) {
    channel = new BroadcastChannel(CHANNEL);
    channel.onmessage = ({ data }: MessageEvent<Message>) => {
      for (const listener of [...listeners]) listener(data);
    };
  }
  listeners.add(hear);
  return () => {
    listeners.delete(hear);
    if (listeners.size > 0) return;
    channel?.close();
    channel = null;
  };
}

/** Leads the other windows once this is the main one: says what its chart shows, and shows a symbol
 *  clicked in a page's window with `show`. Returns the stop. */
export function leadWindows(show: (symbol: string, place: ChartPlace) => void): () => void {
  const begin = () => {
    const say = () => {
      const { symbol, interval } = useChartStore.getState();
      post({ kind: 'main', symbol, interval });
    };
    const stops = [
      listen((m) => {
        if (m.kind === 'ask') say();
        if (m.kind === 'chart') show(m.symbol, m.place);
      }),
      useChartStore.subscribe((s, was) => {
        if (s.symbol !== was.symbol || s.interval !== was.interval) say();
      }),
    ];
    leads = true;
    say();
    return () => {
      leads = false;
      for (const stop of stops) stop();
    };
  };
  if (!('locks' in navigator)) return begin();
  const asking = new AbortController();
  let release = (): void => undefined;
  navigator.locks
    .request(MAIN, { signal: asking.signal }, () => {
      const end = begin();
      return new Promise<void>((done) => {
        release = () => {
          end();
          done();
        };
      });
    })
    .catch(() => undefined); // stopped before its turn
  return () => {
    asking.abort();
    release();
  };
}

/** Keeps `useMainWindow` in a window that is not the main one; returns the stop. */
export function watchMain(): () => void {
  const asking = new AbortController();
  let waiting = false;
  /** The lock is given to this window only when no main window holds it. */
  const waitForClose = () => {
    if (waiting || !('locks' in navigator)) return;
    waiting = true;
    navigator.locks
      .request(MAIN, { mode: 'shared', signal: asking.signal }, () => {
        waiting = false;
        useMainWindow.setState({ main: null });
      })
      .catch(() => undefined);
  };
  const stop = listen((m) => {
    if (m.kind !== 'main') return;
    useMainWindow.setState({ main: { symbol: m.symbol, interval: m.interval } });
    waitForClose();
  });
  post({ kind: 'ask' });
  return () => {
    asking.abort();
    stop();
    useMainWindow.setState({ main: null });
  };
}
