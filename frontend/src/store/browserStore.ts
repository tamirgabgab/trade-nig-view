import { useFoldStore } from './foldStore.ts';
import { usePanelWidthStore } from './panelWidthStore.ts';

/**
 * Settings › Storage › The browser's store (DEF5, ADR 0129): what ChartLab keeps in this
 * browser's localStorage, and Forget local layout state, which forgets only the working state of
 * the screen (panel widths, folds, the last Equity worlds result): never the settings, the
 * layouts or `app.db`.
 */

/** Equity worlds' last result and the request it answered. */
export const EQUITY_WORLDS_KEY = 'chartlab.equity-worlds';
/** The Equity tab's last plan view (Settings › Equity › Open on: Last, DEF9). */
export const EQUITY_VIEW_KEY = 'chartlab.equity-view';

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
  const kept = [EQUITY_WORLDS_KEY, EQUITY_VIEW_KEY].map((k) => [k, localStorage.getItem(k)]);
  usePanelWidthStore.setState(usePanelWidthStore.getInitialState(), true);
  useFoldStore.setState(useFoldStore.getInitialState(), true);
  for (const [k] of kept) localStorage.removeItem(k ?? '');
  return () => {
    usePanelWidthStore.setState(widths, true);
    useFoldStore.setState(folds, true);
    for (const [k, v] of kept) if (k != null && v != null) localStorage.setItem(k, v);
  };
}
