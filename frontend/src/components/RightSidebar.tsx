import { lazy, Suspense, useEffect, useRef } from 'react';

import { DeskPanel } from '../desk/DeskPanel.tsx';
import { useUiStore } from '../store/uiStore.ts';
import { AlertsPanel } from './AlertsPanel.tsx';
import { DataQualityPanel } from './DataQualityPanel.tsx';
import { DataWindow } from './DataWindow.tsx';
import { EquityComparePanel } from './EquityComparePanel.tsx';
import { GapsPanel } from './GapsPanel.tsx';
import { ObjectTree } from './ObjectTree.tsx';
import { ScanPanel } from './ScanPanel.tsx';

import { GuideButton } from './GuideButton.tsx';
import { LazyBoundary } from './LazyBoundary.tsx';
import styles from './RightSidebar.module.css';
import { NARROW_QUERY, useMediaQuery } from './useMediaQuery.ts';
import { usePresence } from './usePresence.ts';
import { Rail } from './Rail.tsx';
import { RAIL_ENTRIES } from './railItems.ts';
import { ForecastPanel } from './ForecastPanel.tsx';
import { StatisticsPanel } from './StatisticsPanel.tsx';
import { SymbolCard } from './SymbolCard.tsx';
import { NewsPanel } from './NewsPanel.tsx';
import { RegimePanel } from './RegimePanel.tsx';
import { useSidePanelWidth } from '../store/panelWidthStore.ts';
import { ResizeHandle } from './ResizeHandle.tsx';
import { RiskPanel } from './RiskPanel.tsx';
import { TradePlanTabs } from './TradePlanTabs.tsx';
import { VolatilityPanel } from './VolatilityPanel.tsx';
import { Watchlist } from './Watchlist.tsx';

interface RightSidebarProps {
  className?: string | undefined;
}

// The Strategy tab (Phase 4) loads with its first opening, not with the chart.
const StrategyPanel = lazy(() =>
  import('./StrategyPanel.tsx').then((m) => ({ default: m.StrategyPanel })),
);
// The chat (XY8) too: with its first opening.
const ChatPanel = lazy(() =>
  import('../chat/ChatPanel.tsx').then((m) => ({ default: m.ChatPanel })),
);

/**
 * The side panel (Watchlist, Data window or Gaps) plus the narrow widget bar on the far right. On
 * a wide window the panel is a column (its button collapses it, 280 px at most under 1100 px);
 * below 1024 px it floats over the chart, opened from a button and closed with that button, Esc or a click outside.
 */
export function RightSidebar({ className }: RightSidebarProps) {
  const narrow = useMediaQuery(NARROW_QUERY);
  const { docked, floating } = useUiStore((s) => s.watchlist);
  const tab = useUiStore((s) => s.sidebarTab);
  const closeFloating = useUiStore((s) => s.closeFloatingWatchlist);
  const open = narrow ? floating : docked;
  const panel = usePresence(open ? tab : null);
  const shownTab = RAIL_ENTRIES.find((t) => t.id === panel.shown);
  const asideRef = useRef<HTMLElement>(null);
  const panelWidth = useSidePanelWidth();

  // Floating: Esc or a click outside the sidebar closes it.
  useEffect(() => {
    if (!narrow || !floating) return;
    const onKeyDown = (event: KeyboardEvent) => {
      // An Esc that closed a dialog or panel first (they preventDefault) is not for us.
      if (event.key === 'Escape' && !event.defaultPrevented) closeFloating();
    };
    const onPointerDown = (event: PointerEvent) => {
      if (!(event.target instanceof Node) || !asideRef.current?.contains(event.target)) {
        closeFloating();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('pointerdown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('pointerdown', onPointerDown);
    };
  }, [narrow, floating, closeFloating]);

  return (
    <aside
      ref={asideRef}
      className={[styles.sidebar, className].join(' ')}
      aria-label="Watchlist and details"
    >
      {panel.shown !== null && (
        <section
          id="side-panel"
          className={[styles.panel, narrow ? styles.floating : ''].join(' ')}
          // A width dragged on a larger screen still leaves the chart 360 px on a smaller one.
          style={{
            width: `min(${String(panelWidth)}px, max(260px, calc(100vw - var(--size-widgetbar) - 360px)))`,
          }}
          aria-labelledby="sidebar-title"
          {...panel.attrs}
        >
          <ResizeHandle panel="sidebar" label="Resize the side panel" shown={panelWidth} />
          <div className={styles.panelHeader}>
            <span id="sidebar-title">{shownTab?.title}</span>
            {shownTab?.guide !== undefined && <GuideButton section={shownTab.guide} />}
          </div>
          {/* Keyed by its tab: the content slides in on opening and on each change of tab (UT2). */}
          <div
            key={panel.shown}
            className={
              panel.shown === 'watchlist' ? `${styles.scroll} ${styles.hug}` : styles.scroll
            }
          >
            {panel.shown === 'watchlist' && <Watchlist />}
            {panel.shown === 'objects' && <ObjectTree />}
            {panel.shown === 'alerts' && <AlertsPanel />}
            {panel.shown === 'scan' && <ScanPanel />}
            {panel.shown === 'desk' && <DeskPanel />}
            {panel.shown === 'data' && <DataWindow />}
            {panel.shown === 'gaps' && <GapsPanel />}
            {panel.shown === 'stats' && <StatisticsPanel />}
            {panel.shown === 'forecast' && <ForecastPanel />}
            {panel.shown === 'volatility' && <VolatilityPanel />}
            {panel.shown === 'tradeplan' && <TradePlanTabs />}
            {panel.shown === 'equity' && <EquityComparePanel />}
            {panel.shown === 'risk' && <RiskPanel />}
            {panel.shown === 'regime' && <RegimePanel />}
            {panel.shown === 'news' && <NewsPanel />}
            {panel.shown === 'strategy' && (
              <LazyBoundary>
                <Suspense
                  fallback={
                    <p role="status" data-late="">
                      Loading…
                    </p>
                  }
                >
                  <StrategyPanel />
                </Suspense>
              </LazyBoundary>
            )}
            {panel.shown === 'quality' && <DataQualityPanel />}
            {panel.shown === 'chat' && (
              <LazyBoundary>
                <Suspense
                  fallback={
                    <p role="status" data-late="">
                      Loading…
                    </p>
                  }
                >
                  <ChatPanel />
                </Suspense>
              </LazyBoundary>
            )}
          </div>
          {panel.shown === 'watchlist' && <SymbolCard />}
        </section>
      )}
      <Rail open={open} narrow={narrow} />
    </aside>
  );
}
