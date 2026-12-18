import { lazy, Suspense, type ComponentType } from 'react';

import { DeskPanel } from '../desk/DeskPanel.tsx';
import type { SidebarTab } from '../store/uiStore.ts';
import { AlertsPanel } from './AlertsPanel.tsx';
import { DataQualityPanel } from './DataQualityPanel.tsx';
import { DataWindow } from './DataWindow.tsx';
import { EquityComparePanel } from './EquityComparePanel.tsx';
import { ForecastPanel } from './ForecastPanel.tsx';
import { GapsPanel } from './GapsPanel.tsx';
import { LazyBoundary } from './LazyBoundary.tsx';
import { NewsPanel } from './NewsPanel.tsx';
import { ObjectTree } from './ObjectTree.tsx';
import { RegimePanel } from './RegimePanel.tsx';
import { RiskPanel } from './RiskPanel.tsx';
import { ScanPanel } from './ScanPanel.tsx';
import { StatisticsPanel } from './StatisticsPanel.tsx';
import { TradePlanTabs } from './TradePlanTabs.tsx';
import { VolatilityPanel } from './VolatilityPanel.tsx';
import { Watchlist } from './Watchlist.tsx';

// The Strategy tab (Phase 4) loads with its first opening, not with the chart.
const StrategyPanel = lazy(() =>
  import('./StrategyPanel.tsx').then((m) => ({ default: m.StrategyPanel })),
);
// The chat (XY8) too: with its first opening.
const ChatPanel = lazy(() =>
  import('../chat/ChatPanel.tsx').then((m) => ({ default: m.ChatPanel })),
);

const BODIES: Record<SidebarTab, ComponentType> = {
  watchlist: Watchlist,
  objects: ObjectTree,
  alerts: AlertsPanel,
  scan: ScanPanel,
  desk: DeskPanel,
  data: DataWindow,
  gaps: GapsPanel,
  stats: StatisticsPanel,
  forecast: ForecastPanel,
  volatility: VolatilityPanel,
  tradeplan: TradePlanTabs,
  equity: EquityComparePanel,
  risk: RiskPanel,
  regime: RegimePanel,
  news: NewsPanel,
  strategy: StrategyPanel,
  quality: DataQualityPanel,
  chat: ChatPanel,
};
const LAZY = new Set<SidebarTab>(['strategy', 'chat']);

/** One side panel tab's content: the docked panel draws it once, or twice when split (UT3). */
export function PanelBody({ tab }: { tab: SidebarTab }) {
  const Body = BODIES[tab];
  if (!LAZY.has(tab)) return <Body />;
  return (
    <LazyBoundary>
      <Suspense
        fallback={
          <p role="status" data-late="">
            Loading…
          </p>
        }
      >
        <Body />
      </Suspense>
    </LazyBoundary>
  );
}
