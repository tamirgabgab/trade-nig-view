import { create } from 'zustand';

import type { Address, Fact } from '../api/explain.ts';

export interface Shown {
  /** Each number picked opens a window of its own. */
  id: number;
  of: Address | Fact;
  /** The number as the page has it: read again when the explanation's is newer. */
  value: number | undefined;
  opener: HTMLElement;
}

interface ExplainState {
  /** Explain mode (WV8): each number with an explanation is a button. */
  mode: boolean;
  /** The number the window explains. */
  shown: Shown | null;
}

export const useExplainStore = create<ExplainState>(() => ({ mode: false, shown: null }));

export const openExplain = (shown: Omit<Shown, 'id'>): void => {
  useExplainStore.setState((s) => ({ shown: { ...shown, id: (s.shown?.id ?? 0) + 1 } }));
};
export const closeExplain = (): void => {
  useExplainStore.setState({ shown: null });
};
export const toggleExplainMode = (): void => {
  useExplainStore.setState((s) => ({ mode: !s.mode, shown: null }));
};
