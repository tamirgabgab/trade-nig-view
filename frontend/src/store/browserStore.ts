import { useFoldStore } from './foldStore.ts';
import { usePanelWidthStore } from './panelWidthStore.ts';

/**
 * Settings › Storage › The browser's store (DEF5, ADR 0128): what ChartLab keeps in this
 * browser's localStorage, and Forget local layout state, which forgets only the working state of
 * the screen (panel widths, folds, the last Equity worlds result): never the settings, the
 * layouts or `app.db`.
 */

/** Equity worlds' last result and the request it answered. */
export const EQUITY_WORLDS_KEY = 'chartlab.equity-worlds';

export interface LocalKey {
  key: string;
  /** UTF-16: two bytes a character, as the browser counts its quota. */
  bytes: number;
}

/** Every `chartlab.*` key, largest first. */
export function localKeys(): LocalKey[] {
  const keys: LocalKey[] = [];
  try {
    for (let i = 0; i < localStorage.length; i += 1) {
      const key = localStorage.key(i);
      if (key?.startsWith('chartlab.') !== true) continue;
      keys.push({ key, bytes: 2 * (key.length + (localStorage.getItem(key)?.length ?? 0)) });
    }
  } catch {
    return []; // storage blocked: nothing to list
  }
  return keys.sort((a, b) => b.bytes - a.bytes || a.key.localeCompare(b.key));
}

/** Forget the layout state; the returned function puts it back (the message's Undo). */
export function forgetLocalLayout(): () => void {
  const widths = usePanelWidthStore.getState();
  const folds = useFoldStore.getState();
  const worlds = localStorage.getItem(EQUITY_WORLDS_KEY);
  usePanelWidthStore.setState(usePanelWidthStore.getInitialState(), true);
  useFoldStore.setState(useFoldStore.getInitialState(), true);
  localStorage.removeItem(EQUITY_WORLDS_KEY);
  return () => {
    usePanelWidthStore.setState(widths, true);
    useFoldStore.setState(folds, true);
    if (worlds !== null) localStorage.setItem(EQUITY_WORLDS_KEY, worlds);
  };
}
