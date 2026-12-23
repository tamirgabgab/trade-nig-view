import { useEffect, useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { ActionMenu } from './ActionMenu.tsx';
import { usePresence, type OverlayAttrs } from './usePresence.ts';
import { useSymbolItems } from './useSymbolItems.ts';

interface Opened {
  symbol: string;
  opener: HTMLElement;
  x: number;
  y: number;
}

/**
 * The symbol menu (FL1, ADR 0245): a right-click, Shift+F10 or the Menu key on anything marked
 * `data-symbol-menu={symbol}`, in whatever list it is. Mounted once. The chart, the watchlist and
 * the rail have menus of their own; elsewhere, and on a symbol the app does not know, the browser's
 * opens as before.
 */
export function SymbolMenu() {
  const symbols = useSymbols().data;
  const [opened, setOpened] = useState<Opened | null>(null);
  const menu = usePresence(opened);

  useEffect(() => {
    const onContextMenu = (event: MouseEvent) => {
      if (event.defaultPrevented || !(event.target instanceof Element)) return;
      const opener = event.target.closest<HTMLElement>('[data-symbol-menu]');
      const symbol = opener?.dataset.symbolMenu;
      if (opener === null || symbol === undefined) return;
      if (symbols?.some((s) => s.symbol === symbol) !== true) return;
      event.preventDefault();
      setOpened({ symbol, opener, x: event.clientX, y: event.clientY });
    };
    document.addEventListener('contextmenu', onContextMenu);
    return () => {
      document.removeEventListener('contextmenu', onContextMenu);
    };
  }, [symbols]);

  if (menu.shown === null) return null;
  return (
    <Menu
      key={menu.key}
      at={menu.shown}
      attrs={menu.attrs}
      onClose={() => {
        setOpened(null);
      }}
    />
  );
}

/** Mounted while it is open: the charts, the notes and the lists are read only then. */
function Menu({ at, attrs, onClose }: { at: Opened; attrs: OverlayAttrs; onClose: () => void }) {
  const itemsOf = useSymbolItems();
  return (
    <ActionMenu
      label="Symbol"
      items={itemsOf(at.symbol)}
      attrs={attrs}
      onClose={(restoreFocus) => {
        // Before a pick's own dialog opens, which gives the focus back to the same button.
        if (restoreFocus) at.opener.focus();
        onClose();
      }}
      style={{ position: 'fixed', left: at.x, top: at.y, maxHeight: '100%', overflowY: 'auto' }}
    />
  );
}
