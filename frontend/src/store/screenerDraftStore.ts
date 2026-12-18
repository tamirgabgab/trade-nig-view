import { create } from 'zustand';

import type { ScreenSource } from '../api/screens.ts';
import { newGroup, type Group } from '../screener/screenDraft.ts';

/**
 * The screener's draft (LP9): its rows and symbols, outside the page so a chat proposal (XY10)
 * can load rows into it and Undo can put the last ones back. `loads` counts the drafts loaded
 * from outside: the page then drops the saved screen it showed and its result.
 */
export interface ScreenerDraft {
  groups: Group[];
  source: ScreenSource;
  loads: number;
  setGroups: (groups: Group[]) => void;
  setSource: (source: ScreenSource) => void;
  /** A draft from outside (a proposal, its Undo). */
  load: (groups: Group[], source: ScreenSource) => void;
}

export const useScreenerDraft = create<ScreenerDraft>()((set) => ({
  groups: [newGroup()],
  source: { universe: 'trading' },
  loads: 0,
  setGroups: (groups) => {
    set({ groups });
  },
  setSource: (source) => {
    set({ source });
  },
  load: (groups, source) => {
    set((s) => ({ groups, source, loads: s.loads + 1 }));
  },
}));
