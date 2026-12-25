import { create } from 'zustand';

import type { SavedScreen, ScreenResult, ScreenSource } from '../api/screens.ts';
import { fromFilters, newGroup, type Group } from '../screener/screenDraft.ts';

/**
 * The screener's draft (LP9): its rows and symbols, outside the page so a chat proposal (XY10)
 * can load rows into it and Undo can put the last ones back, and the saved screen it was opened
 * from, so Ctrl+K can open one (WV3), and the result on the page, for the wall of charts (WV4).
 * `loads` counts the drafts loaded: the page then shows that saved screen's name and result, or
 * none.
 */
export interface ScreenerDraft {
  groups: Group[];
  source: ScreenSource;
  loaded: SavedScreen | null;
  result: ScreenResult | null;
  loads: number;
  setGroups: (groups: Group[]) => void;
  setSource: (source: ScreenSource) => void;
  setLoaded: (loaded: SavedScreen) => void;
  setResult: (result: ScreenResult) => void;
  /** Rows from outside (a proposal, its Undo), or a saved screen's with it. */
  load: (groups: Group[], source: ScreenSource, loaded?: SavedScreen | null) => void;
}

export const useScreenerDraft = create<ScreenerDraft>()((set) => ({
  groups: [newGroup()],
  source: { universe: 'trading' },
  loaded: null,
  result: null,
  loads: 0,
  setGroups: (groups) => {
    set({ groups });
  },
  setSource: (source) => {
    set({ source });
  },
  setLoaded: (loaded) => {
    set({ loaded });
  },
  setResult: (result) => {
    set({ result });
  },
  load: (groups, source, loaded = null) => {
    set((s) => ({ groups, source, loaded, result: loaded?.result ?? null, loads: s.loads + 1 }));
  },
}));

/** Open a saved screen: its rows, symbols, name and last result (null: a new screen). */
export const openScreen = (screen: SavedScreen | null) => {
  useScreenerDraft
    .getState()
    .load(
      screen === null ? [newGroup()] : fromFilters(screen.filters),
      screen?.source ?? { universe: 'trading' },
      screen,
    );
};
