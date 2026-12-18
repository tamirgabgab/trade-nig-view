import {
  Activity,
  ArrowLeftRight,
  Bell,
  BookOpen,
  CalendarRange,
  ListFilter,
  MonitorDot,
  Database,
  ChartColumnBig,
  ChartSpline,
  FlaskConical,
  List,
  ListTree,
  MessageSquare,
  Newspaper,
  Radar,
  Route,
  ShieldAlert,
  Waves,
  Sigma,
  Target,
  TableProperties,
} from 'lucide-react';
import { lazy, Suspense, useEffect, useRef } from 'react';

import { DeskPanel } from '../desk/DeskPanel.tsx';
import { useUiStore, type SidebarTab } from '../store/uiStore.ts';
import { AlertsPanel } from './AlertsPanel.tsx';
import { DataQualityPanel } from './DataQualityPanel.tsx';
import { DataWindow } from './DataWindow.tsx';
import { EquityComparePanel } from './EquityComparePanel.tsx';
import { GapsPanel } from './GapsPanel.tsx';
import { ObjectTree } from './ObjectTree.tsx';
import { ScanPanel } from './ScanPanel.tsx';

import { GuideButton } from './GuideButton.tsx';
import { IconButton } from './IconButton.tsx';
import { LazyBoundary } from './LazyBoundary.tsx';
import styles from './RightSidebar.module.css';
import { NARROW_QUERY, useMediaQuery } from './useMediaQuery.ts';
import { usePresence } from './usePresence.ts';
import { useRovingToolbar } from './useRovingToolbar.ts';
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

/** The rail's groups, in its order (G1); the side panel's title is the tab's `title`. */
const GROUPS = ['Market', 'Analysis', 'Strategy', 'Data', 'Claude'] as const;

const TABS: {
  tab: SidebarTab;
  title: string;
  icon: typeof List;
  group: (typeof GROUPS)[number];
  /** Its section of the user guide, for the header's `?`. */
  guide?: string;
}[] = [
  {
    tab: 'watchlist',
    title: 'Watchlist',
    icon: List,
    group: 'Market',
    guide: 'guide-chart#the-watchlist',
  },
  {
    tab: 'data',
    title: 'Data window',
    icon: TableProperties,
    group: 'Market',
    guide: 'guide-chart#data-window',
  },
  {
    tab: 'objects',
    title: 'Object tree',
    icon: ListTree,
    group: 'Market',
    guide: 'guide-chart#object-tree',
  },
  { tab: 'alerts', title: 'Alerts', icon: Bell, group: 'Market', guide: 'guide-chart#alerts' },
  { tab: 'scan', title: 'Scan', icon: Radar, group: 'Market', guide: 'guide-chart#scan' },
  { tab: 'desk', title: 'Desk', icon: Route, group: 'Market', guide: 'guide-desk' },
  {
    tab: 'stats',
    title: 'Statistics',
    icon: Sigma,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#statistics',
  },
  {
    tab: 'forecast',
    title: 'Forecast',
    icon: ChartSpline,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#forecast',
  },
  {
    tab: 'volatility',
    title: 'Volatility',
    icon: Activity,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#volatility',
  },
  {
    tab: 'regime',
    title: 'Regime',
    icon: Waves,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#regime',
  },
  {
    tab: 'risk',
    title: 'Risk',
    icon: ShieldAlert,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#risk',
  },
  {
    tab: 'tradeplan',
    title: 'Trade plan',
    icon: Target,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#trade-plan',
  },
  {
    tab: 'equity',
    title: 'Equity compare',
    icon: ArrowLeftRight,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#equity-compare',
  },
  {
    tab: 'news',
    title: 'News',
    icon: Newspaper,
    group: 'Analysis',
    guide: 'guide-indicators-and-analysis#news',
  },
  {
    tab: 'strategy',
    title: 'Strategy',
    icon: FlaskConical,
    group: 'Strategy',
    guide: 'guide-strategies#the-strategy-tab',
  },
  {
    tab: 'quality',
    title: 'Data quality',
    icon: Database,
    group: 'Data',
    guide: 'guide-data#data-quality',
  },
  { tab: 'gaps', title: 'Gaps', icon: ChartColumnBig, group: 'Data', guide: 'guide-data#gaps' },
  {
    tab: 'chat',
    title: 'Claude chat',
    icon: MessageSquare,
    group: 'Claude',
    guide: 'guide-skills#the-chat-panel',
  },
];

/**
 * The side panel (Watchlist, Data window or Gaps) plus the narrow widget bar on the far right. On
 * a wide window the panel is a column (its button collapses it, 280 px at most under 1100 px);
 * below 1024 px it floats over the chart, opened from a button and closed with that button, Esc or a click outside.
 */
export function RightSidebar({ className }: RightSidebarProps) {
  const narrow = useMediaQuery(NARROW_QUERY);
  const { docked, floating } = useUiStore((s) => s.watchlist);
  const tab = useUiStore((s) => s.sidebarTab);
  const showSidebar = useUiStore((s) => s.showSidebar);
  const openModal = useUiStore((s) => s.openModal);
  const closeFloating = useUiStore((s) => s.closeFloatingWatchlist);
  const open = narrow ? floating : docked;
  const panel = usePresence(open ? tab : null);
  const shownTab = TABS.find((t) => t.tab === panel.shown);
  const asideRef = useRef<HTMLElement>(null);
  // One Tab stop; ↑/↓ move along the rail (UX9).
  const railRef = useRef<HTMLDivElement>(null);
  useRovingToolbar(railRef);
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
          <div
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
      <div
        ref={railRef}
        id="sidebar-rail"
        className={styles.widgetBar}
        role="toolbar"
        aria-label="Sidebar widgets"
        aria-orientation="vertical"
      >
        {GROUPS.map((group) => (
          <div key={group} className={styles.railGroup} role="group" aria-label={group}>
            {TABS.filter((t) => t.group === group).map(({ tab: id, title, icon: Icon }) => {
              const shown = open && tab === id;
              const label = `${shown ? 'Hide' : 'Show'} ${title.toLowerCase()}`;
              return (
                <IconButton
                  key={id}
                  label={label}
                  tooltip={`${group} · ${label}`}
                  icon={<Icon size={20} />}
                  pressed={shown}
                  tooltipSide="left"
                  onClick={() => {
                    showSidebar(id, narrow);
                  }}
                />
              );
            })}
          </div>
        ))}
        <div className={styles.railGroup} role="group" aria-label="Learn">
          <IconButton
            label="Learn pages"
            icon={<BookOpen size={20} />}
            tooltipSide="left"
            aria-haspopup="dialog"
            onClick={() => {
              openModal('learnIndex');
            }}
          />
        </div>
        {/* Last, on its own: a page of its own (LP1), not a side panel. */}
        <div className={styles.railGroup} role="group" aria-label="Pages">
          <IconButton
            label="Open calendar"
            tooltip="Open the calendar: earnings, dividends, splits, holidays, BoI decisions"
            icon={<CalendarRange size={20} />}
            tooltipSide="left"
            onClick={() => {
              useUiStore.getState().setView('calendar');
            }}
          />
          <IconButton
            label="Open screener"
            tooltip="Open the screener: filter a watchlist or the universe on its last closed day"
            icon={<ListFilter size={20} />}
            tooltipSide="left"
            onClick={() => {
              useUiStore.getState().setView('screener');
            }}
          />
          <IconButton
            label="Open watch board"
            tooltip="Open the watch board: every watcher × symbol, its state and distance to firing"
            icon={<MonitorDot size={20} />}
            tooltipSide="left"
            onClick={() => {
              useUiStore.getState().setView('board');
            }}
          />
        </div>
      </div>
    </aside>
  );
}
