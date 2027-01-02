import { useEffect } from 'react';

import { toggleAmounts } from '../store/settingsStore.ts';
import { useUiStore, VIEW_ORDER } from '../store/uiStore.ts';
import { opensIndicators } from './indicatorSearch.ts';
import { opensInterval } from './intervalEntry.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { TOOL_SHORTCUTS } from './drawingTools.ts';
import { useFindStore } from '../store/findStore.ts';
import { useHistoryStore } from '../store/historyStore.ts';
import {
  altKey,
  copiesSnapshot,
  hidesAmounts,
  opensFind,
  opensPalette,
  opensShortcuts,
  redoesChart,
  savesLayout,
  togglesChat,
  undoesChart,
} from './keyTarget.ts';
import { NARROW_QUERY } from './useMediaQuery.ts';
import { opensSymbolSearch } from './symbolSearch.ts';
import { useGlobalHotkey } from './useGlobalHotkey.ts';
import { saveLayoutNow } from '../store/layoutSync.ts';

/** Every global keyboard shortcut of the app, in one place (the `?` dialog lists them). */
export function useAppHotkeys(): void {
  const ui = useUiStore.getState;
  // A typed letter or digit opens symbol search with that key as the query, as on TradingView.
  useGlobalHotkey(opensSymbolSearch, (event) => {
    ui().openModal('symbols', event.key.toUpperCase());
  });
  useGlobalHotkey(opensInterval, () => {
    ui().openModal('interval');
  });
  // Ctrl+S also while a dialog is open (the global hotkeys pause then): never the browser's save.
  // Hide amounts too (QW5): a dialog shows them as a page does. Heard before the widgets, which keep
  // the letters typed in them (an open calendar).
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (savesLayout(event)) saveLayoutNow();
      else if (hidesAmounts(event) && !event.repeat) toggleAmounts();
      else return;
      event.preventDefault();
    };
    window.addEventListener('keydown', onKeyDown, true);
    return () => {
      window.removeEventListener('keydown', onKeyDown, true);
    };
  }, []);
  useGlobalHotkey(undoesChart, () => {
    useHistoryStore.getState().undo();
  });
  useGlobalHotkey(redoesChart, () => {
    useHistoryStore.getState().redo();
  });
  useGlobalHotkey(opensIndicators, () => {
    ui().openModal('indicators');
  });
  // The browser's own beside an open page of the guide: that is what is read then.
  useGlobalHotkey(
    (event) => opensFind(event) && ui().learnFor === null,
    () => {
      useFindStore.getState().show(false);
    },
  );
  // On every view (UX5): `?`, the palette and Alt+Shift+1–9, 0 to a view (6, 7, 8, 9: LP1, LP9, NT6, XY12; 0: DP1).
  useGlobalHotkey(
    opensShortcuts,
    () => {
      ui().openModal('shortcuts');
    },
    true,
  );
  useGlobalHotkey(
    opensPalette,
    () => {
      ui().openModal('palette');
    },
    true,
  );
  // The chat beside every view (XY8): the side panel's tab on the chart, a drawer on a page.
  useGlobalHotkey(
    togglesChat,
    () => {
      ui().toggleChat(window.matchMedia(NARROW_QUERY).matches);
    },
    true,
  );
  for (const [i, view] of VIEW_ORDER.slice(0, 10).entries()) {
    // eslint-disable-next-line react-hooks/rules-of-hooks -- a constant list: same order every render
    useGlobalHotkey(
      altKey(`Digit${String((i + 1) % 10)}`, true),
      () => {
        ui().setView(view);
      },
      true,
    );
  }
  useGlobalHotkey(altKey('KeyA'), () => {
    ui().openModal('alert');
  });
  useGlobalHotkey(copiesSnapshot, () => {
    ui().requestSnapshot('copy');
  });
  // Drawing tools (Alt+T trend line, Alt+H horizontal, Alt+V vertical, Alt+F Fib) and hide all.
  for (const t of TOOL_SHORTCUTS) {
    // eslint-disable-next-line react-hooks/rules-of-hooks -- a constant list: same order every render
    useGlobalHotkey(altKey(`Key${t.shortcut?.slice(-1) ?? ''}`), () => {
      useDrawingStore.getState().setTool(t.type, t.group);
    });
  }
  useGlobalHotkey(altKey('KeyH', true), () => {
    useDrawingStore.getState().toggle('hideAll');
  });
}
