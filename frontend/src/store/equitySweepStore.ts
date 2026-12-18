import { create } from 'zustand';

import type { Schemas } from '../api/client.ts';
import { runEquitySweep, type EquitySweepResult } from '../api/equitySweep.ts';
import { isStopped } from '../api/jobs.ts';
import { useJobStore } from './jobStore.ts';
import { useStrategyStore } from './strategyStore.ts';
import { showsTab, useUiStore } from './uiStore.ts';

const JOB = 'equity-sweep';

interface SweepState {
  /** The Equity compare panel's tab. */
  tab: 'compare' | 'sweep';
  result: EquitySweepResult | null;
  /** The request `result` answered: another one now (a field changed) marks it stale. */
  key: string | null;
  /** The results under the chart (the backtest's row, B2). */
  open: boolean;
  /** The run in the background, with its share done (null until it reports). */
  running: AbortController | null;
  pct: number | null;
  error: string | null;
  setTab: (tab: SweepState['tab']) => void;
  run: (body: Schemas['EquitySweepRequest']) => Promise<void>;
  cancel: () => void;
  /** Show the results under the chart (the backtest's give way) or close them. */
  show: (open: boolean) => void;
}

/** The Equity compare panel's sweep (ES3c): its run in the background and its results, which
 *  share the results row with the backtest's: either one opening closes the other. */
export const useEquitySweepStore = create<SweepState>()((set, get) => {
  const goTo = () => {
    useUiStore.getState().setView('chart');
    useUiStore.getState().openSidebar('equity');
    set({ tab: 'sweep' });
    get().show(true);
  };
  const here = () => {
    const ui = useUiStore.getState();
    return ui.view === 'chart' && (ui.sidebarTab === 'equity' || showsTab(ui, 'equity'));
  };
  return {
    tab: 'compare',
    result: null,
    key: null,
    open: false,
    running: null,
    pct: null,
    error: null,
    setTab: (tab) => {
      set({ tab });
    },
    run: async (body) => {
      get().running?.abort();
      const controller = new AbortController();
      set({ running: controller, pct: null, error: null });
      const track = (pct: number | null, left: number | null) => {
        useJobStore
          .getState()
          .track({ id: JOB, label: 'Equity sweep', pct, left, show: goTo, here });
      };
      track(null, null);
      let done: string | null = null;
      try {
        const result = await runEquitySweep(body, {
          signal: controller.signal,
          onProgress: ({ donePct, leftSeconds }) => {
            set({ pct: donePct });
            track(donePct, leftSeconds);
          },
        });
        set({ result, key: JSON.stringify(body) });
        get().show(true);
        done = 'Equity sweep done';
      } catch (cause) {
        if (!isStopped(cause)) {
          set({ error: cause instanceof Error ? cause.message : 'The sweep failed' });
        }
      } finally {
        // A run another one replaced leaves the chip and the state to it.
        if (get().running === controller) {
          set({ running: null, pct: null });
          useJobStore.getState().end(JOB, done);
        }
      }
    },
    cancel: () => {
      get().running?.abort();
    },
    show: (open) => {
      if (open) useStrategyStore.getState().setResultsOpen(false);
      set({ open });
    },
  };
});

useStrategyStore.subscribe((now, before) => {
  if (now.resultsOpen && !before.resultsOpen) useEquitySweepStore.setState({ open: false });
});
