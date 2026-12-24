import { useEffect, useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { altKey } from './keyTarget.ts';
import { listedAt, placeBy, type Listed } from './listedSymbol.ts';
import styles from './QuickLookCard.module.css';
import { QuickLookCard } from './QuickLookCard.tsx';

/** How long the mouse rests on a row before its card opens. */
const REST_MS = 400;
const toggles = altKey('KeyQ');
const MODIFIERS = ['Alt', 'Control', 'Shift', 'Meta'];

/**
 * The quick look (QW6, ADR 0257): a card about the symbol of a list's row, after the mouse rests on
 * the row or by Alt+Q on the focused one, in every list that marks its symbols (as the symbol menu,
 * FL1). Mounted once. The card is read, never clicked: the pointer passes through it, and nothing is
 * asked of the server before it opens.
 */
export function QuickLook() {
  const symbols = useSymbols().data;
  const byMouse = useSettingsStore((s) => s.general.quickLook);
  const [opened, setOpened] = useState<(Listed & { x: number | null }) | null>(null);

  useEffect(() => {
    let shown: { row: HTMLElement; byKey: boolean } | null = null;
    let timer: number | undefined;
    // The row under the mouse, and whether its card has had its turn: it opens once a visit.
    let over: HTMLElement | null = null;
    let done = false;

    const listed = (at: EventTarget | null) => {
      const found = at instanceof Element ? listedAt(at) : null;
      return symbols?.some((s) => s.symbol === found?.symbol) === true ? found : null;
    };
    const open = (found: Listed, x: number | null) => {
      done = true;
      shown = { row: found.row, byKey: x === null };
      setOpened({ ...found, x });
    };
    const close = () => {
      window.clearTimeout(timer);
      if (shown === null) return;
      shown = null;
      setOpened(null);
    };
    const onPointer = (event: PointerEvent) => {
      if (event.pointerType !== 'mouse') return;
      const found = listed(event.target);
      if ((found?.row ?? null) !== over) {
        if (shown?.byKey !== true) close();
        over = found?.row ?? null;
        done = false;
      }
      window.clearTimeout(timer);
      if (!byMouse || found === null || done || shown !== null) return;
      timer = window.setTimeout(() => {
        if (found.row.isConnected) open(found, event.clientX);
      }, REST_MS);
    };
    // A press picks the row, or drags it: its card is no longer waited for.
    const onPress = () => {
      done = true;
      close();
    };
    const onLeave = () => {
      over = null;
      if (shown?.byKey !== true) close();
    };
    const onScroll = (event: Event) => {
      if (event.target instanceof Node && event.target.contains(shown?.row ?? over)) close();
    };
    const onKey = (event: KeyboardEvent) => {
      if (toggles(event)) {
        const found = shown === null ? listed(document.activeElement) : null;
        if (event.repeat || (shown === null && found === null)) return;
        event.preventDefault();
        onPress();
        if (found !== null) open(found, null);
      } else if (!MODIFIERS.includes(event.key)) {
        if (shown !== null && event.key === 'Escape') {
          event.preventDefault(); // the card's alone: not the floating side panel's too
          event.stopPropagation();
        }
        onPress();
      }
    };
    const listeners = new AbortController();
    const { signal } = listeners;
    window.addEventListener('pointerover', onPointer, { signal });
    window.addEventListener('pointermove', onPointer, { signal });
    window.addEventListener('pointerdown', onPress, { signal, capture: true });
    window.addEventListener('scroll', onScroll, { signal, capture: true });
    window.addEventListener('keydown', onKey, { signal, capture: true });
    document.documentElement.addEventListener('pointerleave', onLeave, { signal });
    return () => {
      listeners.abort();
      close();
    };
  }, [symbols, byMouse]);

  // The browser's own tooltip of the row or its button would cover the card: away while it is open.
  useEffect(() => {
    if (opened === null) return;
    const titles = new Map([opened.row, opened.mark].map((e) => [e, e.title]));
    for (const e of titles.keys()) e.removeAttribute('title');
    return () => {
      for (const [e, title] of titles) if (title !== '' && e.title === '') e.title = title;
    };
  }, [opened]);

  const info = opened && symbols?.find((s) => s.symbol === opened.symbol);
  return (
    <div aria-live="polite" className={styles.live}>
      {opened && info && (
        <QuickLookCard key={info.symbol} info={info} at={placeBy(opened.row, opened.x)} />
      )}
    </div>
  );
}
