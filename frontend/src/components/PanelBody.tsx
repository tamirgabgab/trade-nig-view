import { lazy, Suspense, type ComponentType } from 'react';

import type { SidebarTab } from '../store/uiStore.ts';
import { LazyBoundary } from './LazyBoundary.tsx';
import { Watchlist } from './Watchlist.tsx';

// Every tab but the Watchlist (the first one shown) loads with its first opening, not with the
// chart (OP1; the Strategy tab since Phase 4, the chat since XY8).
const BODIES: Record<SidebarTab, ComponentType> = {
  watchlist: Watchlist,
  objects: lazy(() => import('./ObjectTree.tsx').then((m) => ({ default: m.ObjectTree }))),
  alerts: lazy(() => import('./AlertsPanel.tsx').then((m) => ({ default: m.AlertsPanel }))),
  scan: lazy(() => import('./ScanPanel.tsx').then((m) => ({ default: m.ScanPanel }))),
  desk: lazy(() => import('../desk/DeskPanel.tsx').then((m) => ({ default: m.DeskPanel }))),
  data: lazy(() => import('./DataWindow.tsx').then((m) => ({ default: m.DataWindow }))),
  gaps: lazy(() => import('./GapsPanel.tsx').then((m) => ({ default: m.GapsPanel }))),
  stats: lazy(() => import('./StatisticsPanel.tsx').then((m) => ({ default: m.StatisticsPanel }))),
  forecast: lazy(() => import('./ForecastPanel.tsx').then((m) => ({ default: m.ForecastPanel }))),
  volatility: lazy(() =>
    import('./VolatilityPanel.tsx').then((m) => ({ default: m.VolatilityPanel })),
  ),
  tradeplan: lazy(() => import('./TradePlanTabs.tsx').then((m) => ({ default: m.TradePlanTabs }))),
  equity: lazy(() =>
    import('./EquityComparePanel.tsx').then((m) => ({ default: m.EquityComparePanel })),
  ),
  risk: lazy(() => import('./RiskPanel.tsx').then((m) => ({ default: m.RiskPanel }))),
  regime: lazy(() => import('./RegimePanel.tsx').then((m) => ({ default: m.RegimePanel }))),
  plane: lazy(() => import('./PlanePanel.tsx').then((m) => ({ default: m.PlanePanel }))),
  schematic: lazy(() =>
    import('./SchematicPanel.tsx').then((m) => ({ default: m.SchematicPanel })),
  ),
  news: lazy(() => import('./NewsPanel.tsx').then((m) => ({ default: m.NewsPanel }))),
  strategy: lazy(() => import('./StrategyPanel.tsx').then((m) => ({ default: m.StrategyPanel }))),
  quality: lazy(() =>
    import('./DataQualityPanel.tsx').then((m) => ({ default: m.DataQualityPanel })),
  ),
  chat: lazy(() => import('../chat/ChatPanel.tsx').then((m) => ({ default: m.ChatPanel }))),
};

/** One side panel tab's content: the docked panel draws it once, or twice when split (UT3). */
export function PanelBody({ tab }: { tab: SidebarTab }) {
  const Body = BODIES[tab];
  if (tab === 'watchlist') return <Body />;
  return (
    <LazyBoundary>
      <Suspense
        fallback={
          // data-chunk: the E2E helpers wait for the tab's code (e2e/fixtures.ts openTab).
          <p role="status" data-late="" data-chunk="">
            Loading…
          </p>
        }
      >
        <Body />
      </Suspense>
    </LazyBoundary>
  );
}
