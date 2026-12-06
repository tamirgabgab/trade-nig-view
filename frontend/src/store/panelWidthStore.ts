import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { useMediaQuery } from '../components/useMediaQuery.ts';
import { useSettingsStore } from './settingsStore.ts';

/** The panels that can be resized: the right sidebar's panel and the learn drawer (their width),
 * the backtest results under the chart (its height), and the chart grid's first column and first
 * row (UX11). */
export type Panel = 'sidebar' | 'learn' | 'results' | 'columns' | 'rows';

/** Default, minimum and maximum size of each panel: px (the window also caps it), or for the
 *  grid's splits ‰ of the grid (their default is Settings › Chart's split). */
export const PANEL_WIDTHS: Record<Panel, { initial: number; min: number; max: number }> = {
  sidebar: { initial: 320, min: 260, max: 900 },
  learn: { initial: 580, min: 380, max: 1400 },
  results: { initial: 300, min: 160, max: 1200 },
  columns: { initial: 500, min: 250, max: 750 },
  rows: { initial: 500, min: 250, max: 750 },
};

/** The grid's two lines: null while never dragged, so they follow Settings › Chart (DEF4). */
type Split = 'columns' | 'rows';
type Widths = Record<Exclude<Panel, Split>, number> & Record<Split, number | null>;

const clampWidth = (panel: Panel, width: number) => {
  const { min, max } = PANEL_WIDTHS[panel];
  return Math.round(Math.min(Math.max(width, min), max));
};

const isSplit = (panel: Panel): panel is Split => panel === 'columns' || panel === 'rows';

/** Only finite widths survive from storage, clamped; anything else is the default (a grid line
 *  null: not dragged). */
export function sanitizePersisted(persisted: unknown): Widths {
  const r = isRecord(persisted) ? persisted : {};
  const width = (panel: Panel) => {
    const v = r[panel];
    if (typeof v === 'number' && Number.isFinite(v)) return clampWidth(panel, v);
    return isSplit(panel) ? null : PANEL_WIDTHS[panel].initial;
  };
  return Object.fromEntries(
    (Object.keys(PANEL_WIDTHS) as Panel[]).map((panel) => [panel, width(panel)]),
  ) as Widths;
}

/** The widths the user dragged the side panels to, remembered between visits. */
export const usePanelWidthStore = create<
  Widths & {
    /** A grid line's null: back to Settings' split. */
    setWidth: (panel: Panel, width: number | null) => void;
  }
>()(
  persist(
    (set) => ({
      ...sanitizePersisted(null),
      setWidth: (panel, width) => {
        set({ [panel]: width === null && isSplit(panel) ? null : clampWidth(panel, width ?? 0) });
      },
    }),
    {
      name: 'chartlab.panelWidths',
      version: 2,
      storage: createJSONStorage(() => localStorage),
      partialize: (s): Widths => sanitizePersisted(s),
      // Version 1 always kept the grid lines, at 500 when never dragged: that one follows Settings.
      migrate: (persisted, version) => {
        const widths = sanitizePersisted(persisted);
        if (version >= 2) return widths;
        return {
          ...widths,
          columns: widths.columns === 500 ? null : widths.columns,
          rows: widths.rows === 500 ? null : widths.rows,
        };
      },
      merge: (persisted, current) => ({ ...current, ...sanitizePersisted(persisted) }),
    },
  ),
);

/** At 1024–1099 px the docked side panel is at most 280 px wide, so the chart keeps its room
 *  (UX11); a width dragged on a larger screen comes back there. */
const COMPACT_PANEL = { query: '(min-width: 1024px) and (max-width: 1099px)', width: 280 };

/** The side panel's width as shown: the dragged one, capped on a compact window. */
export function useSidePanelWidth(): number {
  const width = usePanelWidthStore((s) => s.sidebar);
  return useMediaQuery(COMPACT_PANEL.query) ? Math.min(width, COMPACT_PANEL.width) : width;
}

/** A grid line's place in ‰ of the grid: where it was dragged, else Settings › Chart's split. */
export function useGridSplit(split: Split): number {
  const dragged = usePanelWidthStore((s) => s[split]);
  const setting = useSettingsStore((s) => s.chart.split[split]);
  return dragged ?? setting;
}
