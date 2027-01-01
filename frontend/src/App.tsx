import {
  Activity,
  lazy,
  Suspense,
  useEffect,
  useLayoutEffect,
  useState,
  type CSSProperties,
  type ReactNode,
} from 'react';

import styles from './App.module.css';
import { useAccountNotes } from './api/accounts.ts';
import { useBackupWarning } from './api/backups.ts';
import { useAlertFirings } from './api/alerts.ts';
import { AlertDialog } from './components/AlertDialog.tsx';
import { PickedAlertsDialog } from './components/PickedAlertsDialog.tsx';
import { PickedListDialog } from './components/PickedListDialog.tsx';
import { WatcherDialog } from './components/WatcherDialog.tsx';
import { BacktestPanel } from './components/BacktestPanel.tsx';
import { BottomBar } from './components/BottomBar.tsx';
import { ChartWorkspace } from './components/ChartWorkspace.tsx';
import { CommandPalette } from './components/CommandPalette.tsx';
import { DrawingToolbar } from './components/DrawingToolbar.tsx';
import { EquitySweepPanel } from './components/EquitySweepPanel.tsx';
import { IndicatorsDialog } from './components/IndicatorsDialog.tsx';
import { IntervalDialog } from './components/IntervalDialog.tsx';
import { LayoutDialogs } from './components/LayoutDialogs.tsx';
import { TemplateDialogs } from './components/TemplateDialogs.tsx';
import { applyGainColors } from './components/gainColors.ts';
import { LazyBoundary } from './components/LazyBoundary.tsx';
import { LearnIndexDialog } from './components/LearnIndexDialog.tsx';
import { PendingAsk } from './components/PendingAsk.tsx';
import { RightSidebar } from './components/RightSidebar.tsx';
import { ShortcutsDialog } from './components/ShortcutsDialog.tsx';
import { SkipLinks } from './components/SkipLinks.tsx';
import { SymbolSearchDialog } from './components/SymbolSearchDialog.tsx';
import { QuickLook } from './components/QuickLook.tsx';
import { SymbolMenu } from './components/SymbolMenu.tsx';
import { SymbolNoteDialog } from './components/SymbolNoteDialog.tsx';
import { ChartBackdropDialog } from './components/ChartBackdropDialog.tsx';
import { PeriodDialog } from './components/PeriodDialog.tsx';
import { TaseSearchDialog } from './components/TaseSearchDialog.tsx';
import { ServerDown } from './components/ServerDown.tsx';
import { Toast } from './components/Toast.tsx';
import { TopToolbar } from './components/TopToolbar.tsx';
import { useAppHotkeys } from './components/useAppHotkeys.ts';
import { useMediaQuery } from './components/useMediaQuery.ts';
import { useReducedMotion } from './components/useReducedMotion.ts';
import { useDefaultChartCheck } from './components/useDefaultChartCheck.ts';
import { useWindowLink } from './components/useWindowLink.ts';
import { useSessionStart } from './components/useSessionStart.ts';
import { WindowTitle } from './components/WindowTitle.tsx';
import { ExplainLayer } from './explain/ExplainLayer.tsx';
import { startAtStartPlace } from './store/startPlace.ts';
import { startBacktestFollow } from './store/backtestFollow.ts';
import { useChartLoad } from './store/chartLoad.ts';
import { useChartStore } from './store/chartStore.ts';
import { usePresence } from './components/usePresence.ts';
import { useLivePrices } from './components/useLivePrices.ts';
import { useFadedView } from './components/useFadedView.ts';
import { startRouter, VIEW_NAME } from './routes.ts';
import { useDemoStore } from './store/demoStore.ts';
import { useEquitySweepStore } from './store/equitySweepStore.ts';
import { recordHistory } from './store/historyStore.ts';
import { PANEL_WIDTHS, usePanelWidthStore, useSidePanelWidth } from './store/panelWidthStore.ts';
import { startLayoutSync } from './store/layoutSync.ts';
import { holdWhileVisible } from './store/notify.ts';
import { onPhone, PHONE_VIEWS } from './store/onPhone.ts';
import { startSettingsSync } from './store/settingsSync.ts';
import { useIndicatorPicks } from './store/indicatorPicksStore.ts';
import { useSettingsStore } from './store/settingsStore.ts';
import { usePracticeStore } from './store/practiceStore.ts';
import { useStrategyStore } from './store/strategyStore.ts';
import { useShownTheme, useTerminal } from './components/useShownTheme.ts';
import { useUiStore, type Modal, type View } from './store/uiStore.ts';
import { useWatchlistStore } from './store/watchlistStore.ts';
import { useFollowStore } from './store/followStore.ts';
import { windowRole } from './store/windowRole.ts';
import { startWorkspaceSync } from './store/workspaceStore.ts';

// The planner and the research pages load with their first visit, not with the chart.
const PlannerPage = lazy(() =>
  import('./planner/PlannerPage.tsx').then((m) => ({ default: m.PlannerPage })),
);
const MarketsPage = lazy(() =>
  import('./markets/MarketsPage.tsx').then((m) => ({ default: m.MarketsPage })),
);
const ResearchPage = lazy(() =>
  import('./research/ResearchPage.tsx').then((m) => ({ default: m.ResearchPage })),
);
const CalendarPage = lazy(() =>
  import('./calendar/CalendarPage.tsx').then((m) => ({ default: m.CalendarPage })),
);
const ScreenerPage = lazy(() =>
  import('./screener/ScreenerPage.tsx').then((m) => ({ default: m.ScreenerPage })),
);
const WatchBoard = lazy(() =>
  import('./board/WatchBoard.tsx').then((m) => ({ default: m.WatchBoard })),
);
const PortfolioPage = lazy(() =>
  import('./portfolio/PortfolioPage.tsx').then((m) => ({ default: m.PortfolioPage })),
);
// The phone's frame and its portfolio (PH2): a chunk the computer never asks for.
const PhoneFrame = lazy(() =>
  import('./phone/PhoneFrame.tsx').then((m) => ({ default: m.PhoneFrame })),
);
const PhoneChartBar = lazy(() =>
  import('./phone/PhoneChartBar.tsx').then((m) => ({ default: m.PhoneChartBar })),
);
const PhonePanel = lazy(() =>
  import('./phone/PhonePanel.tsx').then((m) => ({ default: m.PhonePanel })),
);
const PhoneAlerts = lazy(() =>
  import('./phone/PhoneAlerts.tsx').then((m) => ({ default: m.PhoneAlerts })),
);
const PhonePortfolio = lazy(() =>
  import('./phone/PhonePortfolio.tsx').then((m) => ({ default: m.PhonePortfolio })),
);
const SaleDialog = lazy(() =>
  import('./portfolio/SaleDialog.tsx').then((m) => ({ default: m.SaleDialog })),
);
const TodayPage = lazy(() =>
  import('./today/TodayPage.tsx').then((m) => ({ default: m.TodayPage })),
);
const WallPage = lazy(() => import('./wall/WallPage.tsx').then((m) => ({ default: m.WallPage })));
const DayPage = lazy(() => import('./day/DayPage.tsx').then((m) => ({ default: m.DayPage })));
const SymbolPage = lazy(() =>
  import('./symbol/SymbolPage.tsx').then((m) => ({ default: m.SymbolPage })),
);
const StatusPage = lazy(() =>
  import('./status/StatusPage.tsx').then((m) => ({ default: m.StatusPage })),
);
const AgentsPage = lazy(() =>
  import('./agents/AgentsPage.tsx').then((m) => ({ default: m.AgentsPage })),
);
const ChatDrawer = lazy(() =>
  import('./chat/ChatDrawer.tsx').then((m) => ({ default: m.ChatDrawer })),
);
const DemoWindow = lazy(() =>
  import('./demo/DemoWindow.tsx').then((m) => ({ default: m.DemoWindow })),
);
// Settings and the synthetic symbol's dialog (their forms) too: with their first opening (OP1).
const SettingsDialog = lazy(() =>
  import('./components/SettingsDialog.tsx').then((m) => ({ default: m.SettingsDialog })),
);
const SyntheticSymbolDialog = lazy(() =>
  import('./components/SyntheticSymbolDialog.tsx').then((m) => ({
    default: m.SyntheticSymbolDialog,
  })),
);

/** A dialog loaded on its first opening, then kept mounted (its closing animation). */
function OnceOpened({ modals, children }: { modals: Modal[]; children: ReactNode }) {
  const open = useUiStore((s) => s.modal !== null && modals.includes(s.modal));
  const [opened, setOpened] = useState(false);
  if (open && !opened) setOpened(true);
  if (!opened) return null;
  return (
    <LazyBoundary>
      <Suspense fallback={null}>{children}</Suspense>
    </LazyBoundary>
  );
}

type PageComponent = (props: { className: string | undefined }) => ReactNode;

/** The views over the chart, each with what its loading line names. */
const PAGES: [View, string, PageComponent][] = [
  ['markets', 'markets', MarketsPage],
  ['research', 'sectors', ResearchPage],
  ['planner', 'planner', PlannerPage],
  ['agents', 'agents', AgentsPage],
  ['calendar', 'calendar', CalendarPage],
  ['screener', 'screener', ScreenerPage],
  ['board', 'watch board', WatchBoard],
  ['portfolio', 'portfolio', PortfolioPage],
  ['today', 'today', TodayPage],
  ['wall', 'wall', WallPage],
  ['day', 'day', DayPage],
  ['symbol', 'symbol', SymbolPage],
  ['status', 'status', StatusPage],
  ['alerts', 'alerts', PhoneAlerts], // the phone's alone (PH3)
];

/** Application shell: five regions laid out like a desktop charting terminal, and the backtest
 * results (B2) or the Equity compare sweep's (ES3c) under the chart when they are open. */
export function App() {
  const theme = useShownTheme();
  const accent = useSettingsStore((s) => s.accent);
  const textScale = useSettingsStore((s) => s.textScale);
  // Settings › Numbers (DEF1): a change re-renders the app from here, so every number is
  // written again at once (`format` reads them); the chart reads its own (ChartArea).
  const colorGains = useSettingsStore((s) => s.numbers).colorGains;
  // Settings › Appearance's interface (DEF3): each a `data-*` on the root that tokens.css reads.
  const density = useSettingsStore((s) => s.density);
  const pnl = useSettingsStore((s) => s.pnl);
  const gainColor = useSettingsStore((s) => (s.pnl === 'my_colors' ? s.gainColor : null));
  const lossColor = useSettingsStore((s) => (s.pnl === 'my_colors' ? s.lossColor : null));
  const focus = useSettingsStore((s) => s.focus);
  const font = useSettingsStore((s) => s.font);
  // Terminal mode (ER6): monospace numbers, unless another font for them was picked.
  const terminal = useTerminal();
  const picked = useSettingsStore((s) => s.numberFont);
  const numberFont = terminal && picked === 'text' ? 'mono' : picked;
  const tone = useSettingsStore((s) => s.tone);
  // Blue/orange gains take the blue/orange correlation pair: it moves to purple/teal.
  const correlation = useSettingsStore((s) =>
    pnl === 'blue_orange' ? 'purple_teal' : s.correlation,
  );
  const reduced = useReducedMotion();
  // Settings › Dates & time and Currency (DEF2): the same, for every date, time and amount.
  useSettingsStore((s) => s.dates);
  useSettingsStore((s) => s.currency);
  // Hide amounts (QW5): the same, and the fields that hold one (global.css).
  const amountsHidden = useSettingsStore((s) => s.privacy.hide_amounts);
  // The view shown, behind the store's by one cross-fade (UT2).
  const view = useFadedView();
  const demoOpen = useDemoStore((s) => s.open);
  const phone = onPhone();
  const chatOver = useUiStore((s) => s.chatOver);
  // The pages visited so far: each stays mounted from its first visit (UX5).
  const [visited, setVisited] = useState<ReadonlySet<View>>(() => new Set([view]));
  if (!visited.has(view)) setVisited(new Set([...visited, view]));
  // The chart too, and with it its panels: not under a page opened first, until one needs it (DH2).
  const chartWanted = useChartLoad((s) => s.wanted);
  const charted = visited.has('chart') || chartWanted;
  const open = useStrategyStore((s) => s.resultsOpen);
  const asked = useStrategyStore((s) =>
    [s.run, s.sweep, s.walk, s.luck, s.watchlistRun, s.screen].some((x) => x !== null),
  );
  const practice = usePracticeStore((s) => s.session !== null || s.shown !== null);
  const results = open && (asked || practice);
  // The Equity compare sweep's results (ES3c) take the same row when the backtest's are closed.
  const equitySweep = useEquitySweepStore((s) => s.open && s.result !== null) && !results;
  // A learn page on the chart of a wide window takes a column at the right edge (F8): the chart
  // narrows instead of being covered, price scale included. Elsewhere it lies over the page.
  const learnWidth = usePanelWidthStore((s) => s.learn);
  const sidePanel = useSidePanelWidth();
  const docked = useUiStore((s) => s.watchlist.docked);
  // Through the drawer's exit too (the same presence as ChartArea's), so it never jumps over the chart.
  const learnOnChart = usePresence(useUiStore((s) => (s.view === 'chart' ? s.learnFor : null)));
  // Its own threshold: from 1,024 px the side panel docks, but the drawer still lies over the chart
  // below 1,100 px (a column beside both would leave the chart under 300 px).
  const narrow = useMediaQuery('(max-width: 1099px)');
  const learnColumn = learnOnChart.shown !== null && !narrow && !phone;
  // The chart keeps 400px beside the left toolbar and the rail (100px) and a docked side panel;
  // the drawer gives way down to its own minimum.
  const chrome = 500 + (docked ? sidePanel : 0);
  // Before paint, so the chart (a child) reads the new tokens when it repaints.
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset['theme'] = theme;
    root.dataset['accent'] = accent;
    root.style.setProperty('--text-scale', String(textScale));
    root.dataset['gains'] = colorGains ? 'on' : 'off';
    Object.assign(root.dataset, { density, pnl, focus, font, numberFont, tone, correlation });
    root.toggleAttribute('data-reduced', reduced);
    root.toggleAttribute('data-terminal', terminal);
    root.toggleAttribute('data-amounts-hidden', amountsHidden);
    applyGainColors(root, { gain: gainColor, loss: lossColor }); // reads the tokens set above
  }, [
    theme,
    accent,
    textScale,
    colorGains,
    density,
    pnl,
    gainColor,
    lossColor,
    focus,
    font,
    numberFont,
    tone,
    correlation,
    reduced,
    terminal,
    amountsHidden,
  ]);
  useAppHotkeys();
  useAlertFirings();
  useAccountNotes();
  useBackupWarning();
  useSessionStart(); // reads the symbols: a new list renders every name again (FL1)
  useDefaultChartCheck();
  useLivePrices();
  // Before the recent list below: a symbol picked here stops following before it is noted.
  useWindowLink();
  // Undo/redo records every chart change from here on.
  useEffect(() => recordHistory(), []);
  useEffect(() => startWorkspaceSync(), []);
  // The open layout is loaded from the backend, then saved after every change.
  useEffect(() => startLayoutSync(), []);
  useEffect(() => holdWhileVisible(), []);
  // The settings and my defaults live in app.db (DEF0); the stores keep a local copy.
  useEffect(() => startSettingsSync(), []);
  // Symbol search's recent list: every symbol the chart opens, however it was picked (SA1), but
  // not one passed with the watchlist's keys (FL1).
  useEffect(
    () =>
      useChartStore.subscribe((s, p) => {
        // Nor one that came from the main window, which notes it itself (DH7).
        const followed = windowRole === 'follow' && useFollowStore.getState().on;
        if (s.symbol !== p.symbol && s.symbol !== useWatchlistStore.getState().ahead && !followed)
          useIndicatorPicks.getState().noteOpened(s.symbol);
      }),
    [],
  );
  // The address follows the place, and Back and a reload keep it (UX9).
  useEffect(() => startAtStartPlace(), []);
  useEffect(() => startBacktestFollow(), []);
  useEffect(() => startRouter(() => useChartStore.getState().symbol), []);
  return (
    <div
      className={[
        styles.shell,
        (results || equitySweep) && styles.withResults,
        learnColumn && styles.withLearn,
        phone && styles.phone,
      ]
        .filter(Boolean)
        .join(' ')}
      // The drawer reads the same width (it is fixed over this column).
      style={
        learnColumn
          ? ({
              '--learn-column': `clamp(${String(PANEL_WIDTHS.learn.min)}px, calc(100vw - ${String(chrome)}px), ${String(learnWidth)}px)`,
            } as CSSProperties)
          : undefined
      }
    >
      <SkipLinks />
      {phone ? (
        <LazyBoundary className={styles.planner}>
          <Suspense fallback={null}>
            <PhoneFrame />
          </Suspense>
        </LazyBoundary>
      ) : (
        <>
          <TopToolbar className={styles.top} />
          {/* Under a page: out of the Tab order and the accessibility tree while it is open. */}
          <div className={styles.contents} inert={view !== 'chart'}>
            <DrawingToolbar className={styles.left} />
          </div>
        </>
      )}
      <ChartWorkspace className={styles.chart} loaded={charted} />
      {charted && (
        <div className={styles.contents} inert={view !== 'chart'}>
          {!phone && <BacktestPanel className={styles.results} />}
          {equitySweep && <EquitySweepPanel className={styles.results} />}
          {phone ? (
            <Suspense fallback={null}>
              <PhonePanel />
              <PhoneChartBar className={styles.bottom} />
            </Suspense>
          ) : (
            <>
              <RightSidebar className={styles.right} />
              <BottomBar className={styles.bottom} />
            </>
          )}
        </div>
      )}
      {/* Over the chart, which stays mounted once visited (its state and data survive the visit). A page stays
          mounted too once visited (UX5): hidden, it keeps its tab, profile and results, and its
          effects (polling) stop until it is shown again. */}
      {PAGES.map(([id, what, Page]) =>
        visited.has(id) ? (
          <Activity key={id} mode={view === id ? 'visible' : 'hidden'}>
            <LazyBoundary className={`${styles.planner} ${styles.loading}`}>
              <Suspense
                fallback={
                  <p className={`${styles.planner} ${styles.loading}`} role="status" data-late="">
                    Loading the {what}…
                  </p>
                }
              >
                {phone && !PHONE_VIEWS.has(id) ? (
                  <p className={`${styles.planner} ${styles.loading}`}>
                    {VIEW_NAME[id]} is not on the phone. Open it on the computer.
                  </p>
                ) : phone && id === 'portfolio' ? (
                  <PhonePortfolio className={styles.planner} />
                ) : (
                  <Page className={styles.planner} />
                )}
              </Suspense>
            </LazyBoundary>
          </Activity>
        ) : null,
      )}
      {/* The chat over a page (XY8); on the chart it is the side panel's tab. */}
      {view !== 'chart' && chatOver && (
        <LazyBoundary>
          <Suspense fallback={null}>
            <ChatDrawer />
          </Suspense>
        </LazyBoundary>
      )}
      {/* Over every view: a note (an account's fill, a saved layout) shows wherever one is. */}
      <Toast />
      {!phone && <ServerDown />}
      <WindowTitle />
      <SymbolSearchDialog />
      <OnceOpened modals={['synthetic', 'syntheticDelete']}>
        <SyntheticSymbolDialog />
      </OnceOpened>
      <SymbolNoteDialog />
      <SymbolMenu />
      <QuickLook />
      <ExplainLayer />
      {/* The demo centre's window (DC1): over every view until it is closed. */}
      {demoOpen && (
        <LazyBoundary>
          <Suspense fallback={null}>
            <DemoWindow />
          </Suspense>
        </LazyBoundary>
      )}
      <ChartBackdropDialog />
      <PeriodDialog />
      <TaseSearchDialog />
      <IndicatorsDialog />
      <IntervalDialog />
      <ShortcutsDialog />
      {!phone && <CommandPalette />}
      <OnceOpened modals={['settings']}>
        <SettingsDialog />
      </OnceOpened>
      <LayoutDialogs />
      <TemplateDialogs />
      <LearnIndexDialog />
      <AlertDialog />
      <WatcherDialog />
      <PickedAlertsDialog />
      <PickedListDialog />
      <OnceOpened modals={['sale']}>
        <SaleDialog />
      </OnceOpened>
      {/* Last: a question asked from inside a dialog (Settings' Reset, Clear the bars cache)
          shows over it. */}
      <PendingAsk />
    </div>
  );
}
