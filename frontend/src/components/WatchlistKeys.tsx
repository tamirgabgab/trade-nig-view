import { useEffect, useRef } from 'react';

import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { flipStep } from './keyTarget.ts';
import { useGlobalHotkey } from './useGlobalHotkey.ts';

/** The chart follows this long after the last press: a held key loads none of the symbols passed. */
const FLIP_MS = 150;

/**
 * Flipping through the watchlist from the keyboard, while it is on screen (FL1, ADR 0245): a key
 * marks the next row at once and the chart follows when the keys rest. `order`: the symbols as the
 * list shows them. Off in a replay, which another symbol would end.
 */
export function WatchlistKeys({ order }: { order: readonly string[] }) {
  const symbol = useChartStore((s) => s.symbol);
  const setSymbol = useChartStore((s) => s.setSymbol);
  const ahead = useWatchlistStore((s) => s.ahead);
  const replaying = useReplayStore((s) => s.mode !== 'off');

  // What was pressed last: after a click on a scrolling panel's text the focus is on the body, as
  // after a click on the chart, but Space pages that panel.
  const pressed = useRef<Element | null>(null);
  useEffect(() => {
    const onPointerDown = (event: PointerEvent) => {
      pressed.current = event.target instanceof Element ? event.target : null;
    };
    window.addEventListener('pointerdown', onPointerDown, true);
    return () => {
      window.removeEventListener('pointerdown', onPointerDown, true);
    };
  }, []);

  // Kept from the match for the action: by then the key's default is prevented, a 0 to flipStep.
  const step = useRef(0);
  useGlobalHotkey(
    (event) => {
      step.current = replaying ? 0 : flipStep(event, pressed.current);
      return step.current !== 0;
    },
    () => {
      // From the marked row; when the list does not hold it, from the focused one, else the first.
      const marked = order.indexOf(ahead ?? symbol);
      const focused = document.activeElement?.getAttribute('data-symbol') ?? '';
      const at = marked === -1 ? order.indexOf(focused) : marked;
      const next = order[Math.min(Math.max(at + step.current, 0), order.length - 1)];
      if (next !== undefined) useWatchlistStore.setState({ ahead: next });
    },
  );

  useEffect(() => {
    if (ahead === null) return;
    const row = document.querySelector<HTMLElement>('tr[data-symbol][aria-current]');
    row?.scrollIntoView({ block: 'nearest' });
    if (document.activeElement?.matches('tr[data-symbol]')) row?.focus();
    const timer = window.setTimeout(() => {
      // In this order: the undo history and Recent tell a flip by `ahead` being the new symbol.
      setSymbol(ahead);
      useWatchlistStore.setState({ ahead: null });
    }, FLIP_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, [ahead, setSymbol]);

  // Another symbol picked meanwhile, a replay started or the list closed: the chart does not follow.
  useEffect(
    () => () => {
      useWatchlistStore.setState({ ahead: null });
    },
    [symbol, replaying],
  );

  return null;
}
