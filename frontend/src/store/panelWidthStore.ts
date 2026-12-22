import { useSyncExternalStore } from 'react';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { NO_SPLIT_QUERY, useMediaQuery } from '../components/useMediaQuery.ts';
import { useSettingsStore } from './settingsStore.ts';
import { SIDEBAR_TABS, useUiStore, type SidebarTab } from './uiStore.ts';

/** The panels that can be resized: the right sidebar's panel and the learn drawer (their width),
 * the backtest results under the chart (its height), the chart grid's first column and first
 * row (UX11), and the lower tab of a split side panel (its height, UT3). */
export type Panel = 'sidebar' | 'learn' | 'results' | 'columns' | 'rows' | 'below';

/** Default, minimum and maximum size of each panel: px (the window also caps it), or for the
 *  grid's splits ‰ of the grid (their default is Settings › Chart's split). */
export const PANEL_WIDTHS: Record<Panel, { initial: number; min: number; max: number }> = {
  // Half of a wide screen is more than 900 px: the window's cap keeps the chart's room (UT3).
  sidebar: { initial: 320, min: 260, max: 1400 },
  learn: { initial: 580, min: 380, max: 1400 },
  results: { initial: 300, min: 160, max: 1200 },
  columns: { initial: 500, min: 250, max: 750 },
  rows: { initial: 500, min: 250, max: 750 },
  below: { initial: 320, min: 160, max: 1200 },
};

/** A side panel tab's width: px, or half the window (UT3). */
export type TabWidth = number | 'wide';
/** Where a tab never widened or dragged starts: Strategy (the user's answer before UT3) and the
 *  Schematic (LK12) wide, the others at the panel's width (`sidebar`, as dragged before UT3). */
const TAB_DEFAULTS: Partial<Record<SidebarTab, TabWidth>> = {
  strategy: 'wide',
  schematic: 'wide',
};

/** The grid's two lines: null while never dragged, so they follow Settings › Chart (DEF4). */
type Split = 'columns' | 'rows';
type Widths = Record<Exclude<Panel, Split>, number> &
  Record<Split, number | null> & { tabs: Partial<Record<SidebarTab, TabWidth>> };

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
  const tabs = isRecord(r['tabs']) ? r['tabs'] : {};
  return {
    ...Object.fromEntries(
      (Object.keys(PANEL_WIDTHS) as Panel[]).map((panel) => [panel, width(panel)]),
    ),
    tabs: Object.fromEntries(
      SIDEBAR_TABS.flatMap((tab): [SidebarTab, TabWidth][] => {
        const v = tabs[tab];
        if (v === 'wide') return [[tab, v]];
        return typeof v === 'number' && Number.isFinite(v) ? [[tab, clampWidth('sidebar', v)]] : [];
      }),
    ),
  } as Widths;
}

/** The widths the user dragged the side panels to, remembered between visits. */
export const usePanelWidthStore = create<
  Widths & {
    /** A grid line's null: back to Settings' split. */
    setWidth: (panel: Panel, width: number | null) => void;
    /** A side panel tab's width; null: back to its default. */
    setTabWidth: (tab: SidebarTab, width: TabWidth | null) => void;
  }
>()(
  persist(
    (set) => ({
      ...sanitizePersisted(null),
      setWidth: (panel, width) => {
        set({ [panel]: width === null && isSplit(panel) ? null : clampWidth(panel, width ?? 0) });
      },
      setTabWidth: (tab, width) => {
        set(({ tabs }) => {
          const rest = Object.fromEntries(Object.entries(tabs).filter(([id]) => id !== tab));
          if (width === null) return { tabs: rest };
          return {
            tabs: { ...rest, [tab]: width === 'wide' ? width : clampWidth('sidebar', width) },
          };
        });
      },
    }),
    {
      name: 'chartlab.panelWidths',
      version: 3,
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

/** `tab`'s width: as widened or dragged, else its default. */
export function useTabWidth(tab: SidebarTab): TabWidth {
  return usePanelWidthStore((s) => s.tabs[tab] ?? TAB_DEFAULTS[tab] ?? s.sidebar);
}

const onResize = (notify: () => void) => {
  window.addEventListener('resize', notify);
  return () => {
    window.removeEventListener('resize', notify);
  };
};
const useWindowWidth = () => useSyncExternalStore(onResize, () => window.innerWidth);

/** The side panel's width as shown, in px: from 1100 px its open tab's (half the window when
 *  wide, but the panel's width beside a learn page on the chart); below, the one panel width,
 *  capped on a compact window. */
export function useSidePanelWidth(): number {
  const width = useTabWidth(useUiStore((s) => s.sidebarTab));
  const panel = usePanelWidthStore((s) => s.sidebar);
  const windowWidth = useWindowWidth();
  const small = useMediaQuery(NO_SPLIT_QUERY);
  const learning = useUiStore((s) => s.view === 'chart' && s.learnFor !== null);
  const px =
    small || (width === 'wide' && learning)
      ? panel
      : width === 'wide'
        ? Math.round(windowWidth / 2)
        : width;
  return useMediaQuery(COMPACT_PANEL.query) ? Math.min(px, COMPACT_PANEL.width) : px;
}

/** A grid line's place in ‰ of the grid: where it was dragged, else Settings › Chart's split. */
export function useGridSplit(split: Split): number {
  const dragged = usePanelWidthStore((s) => s[split]);
  const setting = useSettingsStore((s) => s.chart.split[split]);
  return dragged ?? setting;
}
