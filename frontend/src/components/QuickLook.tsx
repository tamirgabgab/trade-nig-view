import { useEffect, useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { altKey } from './keyTarget.ts';
import { listedAt, placeBy, type Listed } from './listedSymbol.ts';
import { QuickLookCard } from './QuickLookCard.tsx';

/** How long the mouse rests on a row before its card opens. */
const REST_MS = 400;
const toggles = altKey('KeyQ');
const MODIFIERS = ['Alt', 'Control', 'Shift', 'Meta'];

/**
 * The quick look (QW6, ADR 0256): a card about the symbol of a list's row, after the mouse rests on
 * the row or by Alt+Q on the focused one, in every list that marks its symbols (as the symbol menu,
 * FL1). Mounted once. The card is read, never clicked: the pointer passes through it, and nothing is
 * asked of the server before it opens.
 */
export function QuickLook() {
  const symbols = useSymbols().data;
  const byMouse = useSettingsStore((s) => s.general.quickLook);
  const [opened, setOpened] = useState<(Listed & { x: number | null }) | null>(null);

  useEffect(() => {
    let shown: 'mouse' | 'key' | null = null;
    let timer: number | undefined;
    // The row under the mouse, and whether its card has had its turn: it opens once a visit.
    let over: HTMLElement | null = null;
    let done = false;

    const listed = (at: EventTarget | null) => {
      const found = at instanceof Element ? listedAt(at) : null;
      return symbols?.some((s) => s.symbol === found?.symbol) === true ? found : null;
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
        if (shown === 'mouse') close();
        over = found?.row ?? null;
        done = false;
      }
      window.clearTimeout(timer);
      if (!byMouse || found === null || done || shown !== null) return;
      timer = window.setTimeout(() => {
        if (!found.row.isConnected) return;
        done = true;
        shown = 'mouse';
        setOpened({ ...found, x: event.clientX });
      }, REST_MS);
    };
    // A press picks the row, or drags it: its card is no longer waited for.
    const onPress = () => {
      done = true;
      close();
    };
    const onLeave = () => {
      over = null;
      if (shown !== 'key') close();
    };
    const onScroll = (event: Event) => {
      if (event.target instanceof Node && event.target.contains(over)) close();
    };
    const onKey = (event: KeyboardEvent) => {
      if (toggles(event)) {
        const found = shown === null ? listed(document.activeElement) : null;
        if (event.repeat || (shown === null && found === null)) return;
        event.preventDefault();
        done = true;
        close();
        if (found === null) return;
        shown = 'key';
        setOpened({ ...found, x: null });
      } else if (!MODIFIERS.includes(event.key)) {
        done = true;
        if (shown !== null && event.key === 'Escape') {
          event.preventDefault(); // the card's alone: not the floating side panel's too
          event.stopPropagation();
        }
        close();
      }
    };
    const root = document.documentElement;
    window.addEventListener('pointerover', onPointer);
    window.addEventListener('pointermove', onPointer);
    window.addEventListener('pointerdown', onPress, true);
    window.addEventListener('scroll', onScroll, true);
    window.addEventListener('keydown', onKey, true);
    root.addEventListener('pointerleave', onLeave);
    return () => {
      close();
      window.removeEventListener('pointerover', onPointer);
      window.removeEventListener('pointermove', onPointer);
      window.removeEventListener('pointerdown', onPress, true);
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('keydown', onKey, true);
      root.removeEventListener('pointerleave', onLeave);
    };
  }, [symbols, byMouse]);

  // The browser's own tooltip of the row or its button would cover the card: away while it is open.
  useEffect(() => {
    if (opened === null) return;
    const titled = [...new Set([opened.row, opened.mark])].filter((e) => e.title !== '');
    const titles = titled.map((e) => e.title);
    for (const e of titled) e.removeAttribute('title');
    return () => {
      for (const [i, e] of titled.entries()) if (e.title === '') e.title = titles[i] ?? '';
    };
  }, [opened]);

  const info = opened && symbols?.find((s) => s.symbol === opened.symbol);
  return (
    <div aria-live="polite">
      {opened && info && (
        <QuickLookCard key={info.symbol} info={info} at={placeBy(opened.row, opened.x)} />
      )}
    </div>
  );
}
