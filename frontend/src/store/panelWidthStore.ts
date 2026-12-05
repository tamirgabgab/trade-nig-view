import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { useMediaQuery } from '../components/useMediaQuery.ts';

/** The panels that can be resized: the right sidebar's panel and the learn drawer (their width),
 * the backtest results under the chart (its height), and the chart grid's first column and first
 * row (UX11). */
export type Panel = 'sidebar' | 'learn' | 'results' | 'columns' | 'rows';

const PANELS: readonly Panel[] = ['sidebar', 'learn', 'results', 'columns', 'rows'];

/** Default, minimum and maximum size of each panel: px (the window also caps it), or for the
 *  grid's splits ‰ of the grid. */
export const PANEL_WIDTHS: Record<Panel, { initial: number; min: number; max: number }> = {
  sidebar: { initial: 320, min: 260, max: 900 },
  learn: { initial: 580, min: 380, max: 1400 },
  results: { initial: 300, min: 160, max: 1200 },
  columns: { initial: 500, min: 250, max: 750 },
  rows: { initial: 500, min: 250, max: 750 },
};

type Widths = Record<Panel, number>;

const clampWidth = (panel: Panel, width: number) => {
  const { min, max } = PANEL_WIDTHS[panel];
  return Math.round(Math.min(Math.max(width, min), max));
};

/** Only finite widths survive from storage, clamped; anything else is the default. */
export function sanitizePersisted(persisted: unknown): Widths {
  const r = isRecord(persisted) ? persisted : {};
  const width = (panel: Panel) => {
    const v = r[panel];
    return typeof v === 'number' && Number.isFinite(v)
      ? clampWidth(panel, v)
      : PANEL_WIDTHS[panel].initial;
  };
  return Object.fromEntries(PANELS.map((panel) => [panel, width(panel)])) as Widths;
}

/** The widths the user dragged the side panels to, remembered between visits. */
export const usePanelWidthStore = create<
  Widths & { setWidth: (panel: Panel, width: number) => void }
>()(
  persist(
    (set) => ({
      ...sanitizePersisted(null),
      setWidth: (panel, width) => {
        set({ [panel]: clampWidth(panel, width) });
      },
    }),
    {
      name: 'chartlab.panelWidths',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s): Widths => sanitizePersisted(s),
      migrate: (persisted) => sanitizePersisted(persisted),
      merge: (persisted, current) => ({ ...current, ...sanitizePersisted(persisted) }),
    },
  ),
);

/** At 1024–1099 px the docked side panel is at most 280 px wide, so the chart keeps its room
 *  (UX11); a width dragged on a larger screen comes back there. */
const COMPACT_PANEL = { query: '(max-width: 1099px)', width: 280 };

/** The side panel's width as shown: the dragged one, capped on a compact window. */
export function useSidePanelWidth(): number {
  const width = usePanelWidthStore((s) => s.sidebar);
  return useMediaQuery(COMPACT_PANEL.query) ? Math.min(width, COMPACT_PANEL.width) : width;
}
