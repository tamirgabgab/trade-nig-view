import { useEffect, useRef } from 'react';

import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { markRead } from '../store/layoutSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { windowRole } from '../store/windowRole.ts';
import { newChart } from '../store/chartDefaults.ts';
import {
  chartAt,
  loadChart,
  setGrid,
  shownCharts,
  updateChart,
  useWorkspaceStore,
} from '../store/workspaceStore.ts';

/**
 * Settings › General's start-up chart (DEF3, ADR 0123), once the stored layout is read: with
 * "Restore the last session" off, one chart on the start-up symbol and interval (indicators and
 * drawings stay; with a default chart saved, DEF4, its type, scale and indicators); on, a shown chart's symbol that no longer exists gives way to the start-up
 * symbol, with a toast.
 */
export function useSessionStart(): void {
  const symbols = useSymbols().data;
  const read = useLayoutStore((s) => s.status !== 'loading');
  const done = useRef(false);
  useEffect(() => {
    if (done.current || !read || symbols === undefined) return;
    done.current = true;
    const settings = useSettingsStore.getState();
    const { restoreSession, startSymbol, startInterval } = settings.general;
    const chart = useChartStore.getState();
    // The window that follows (DH7) opens on the main window's symbol, in its own look.
    if (!restoreSession && windowRole !== 'follow') {
      setGrid('1x1');
      // The default chart (DEF4), when one is saved, on the start-up symbol and interval.
      if (settings.chart.defaultChart !== null) {
        const taken = useWorkspaceStore.getState().charts.flatMap((c) => c?.instances ?? []);
        const fresh = newChart(settings.chart, chart, false, taken);
        loadChart({ ...fresh, chart: { ...fresh.chart, symbol: startSymbol } });
      }
      chart.setSymbol(startSymbol);
      chart.setInterval(startInterval);
      markRead();
      return;
    }
    const known = new Set(symbols.map((s) => s.symbol));
    if (known.size === 0) return; // an empty universe says nothing about the charts' symbols
    const workspace = useWorkspaceStore.getState();
    const gone: string[] = [];
    for (let slot = 0; slot < shownCharts(workspace); slot++) {
      const symbol = chartAt(slot)?.chart.symbol;
      if (symbol === undefined || known.has(symbol)) continue;
      gone.push(symbol);
      if (slot === workspace.active) chart.setSymbol(startSymbol);
      else updateChart(slot, { symbol: startSymbol });
    }
    if (gone.length === 0) return;
    markRead();
    const start = symbols.find((s) => s.symbol === startSymbol)?.display ?? startSymbol;
    useUiStore
      .getState()
      .showToast(
        `${gone.join(', ')} ${gone.length > 1 ? 'are' : 'is'} no longer available: showing ${start}`,
      );
  }, [read, symbols]);
}
