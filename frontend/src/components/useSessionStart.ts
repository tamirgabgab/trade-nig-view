import { useEffect, useRef } from 'react';

import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { setGrid } from '../store/workspaceStore.ts';

/**
 * Settings › General's start-up chart (DEF3, ADR 0122), once the stored layout is read: with
 * "Restore the last session" off, one chart on the start-up symbol and interval (indicators and
 * drawings stay); on, a symbol that no longer exists gives way to the start-up symbol, with a toast.
 */
export function useSessionStart(): void {
  const symbols = useSymbols().data;
  const read = useLayoutStore((s) => s.status !== 'loading');
  const done = useRef(false);
  useEffect(() => {
    if (done.current || !read || symbols === undefined) return;
    done.current = true;
    const { restoreSession, startSymbol, startInterval } = useSettingsStore.getState().general;
    const chart = useChartStore.getState();
    if (!restoreSession) {
      setGrid('1x1');
      chart.setSymbol(startSymbol);
      chart.setInterval(startInterval);
    } else if (!symbols.some((s) => s.symbol === chart.symbol)) {
      useUiStore
        .getState()
        .showToast(`${chart.symbol} is no longer available: showing ${startSymbol}`);
      chart.setSymbol(startSymbol);
    }
  }, [read, symbols]);
}
