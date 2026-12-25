import { create } from 'zustand';

import type { SavedScreen, ScreenSource } from '../api/screens.ts';
import { fromFilters, newGroup, type Group } from '../screener/screenDraft.ts';

/**
 * The screener's draft (LP9): its rows and symbols, outside the page so a chat proposal (XY10)
 * can load rows into it and Undo can put the last ones back, and the saved screen it was opened
 * from, so Ctrl+K can open one (WV3). `loads` counts the drafts loaded: the page then shows that
 * saved screen's name and result, or none.
 */
export interface ScreenerDraft {
  groups: Group[];
  source: ScreenSource;
  loaded: SavedScreen | null;
  loads: number;
  setGroups: (groups: Group[]) => void;
  setSource: (source: ScreenSource) => void;
  setLoaded: (loaded: SavedScreen) => void;
  /** Rows from outside (a proposal, its Undo), or a saved screen's with it. */
  load: (groups: Group[], source: ScreenSource, loaded?: SavedScreen | null) => void;
}

export const useScreenerDraft = create<ScreenerDraft>()((set) => ({
  groups: [newGroup()],
  source: { universe: 'trading' },
  loaded: null,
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
  load: (groups, source, loaded = null) => {
    set((s) => ({ groups, source, loaded, loads: s.loads + 1 }));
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
