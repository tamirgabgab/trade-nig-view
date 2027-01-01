import { create } from 'zustand';
import { persist } from 'zustand/middleware';

import type { Alert } from '../api/alerts.ts';
import { isRecord, type Schemas } from '../api/client.ts';
import { NARROW_QUERY, NO_SPLIT_QUERY } from '../components/useMediaQuery.ts';
import { onPhone } from './onPhone.ts';
import { chartStorage } from './windowRole.ts';

/** How long a newly added indicator is drawn thicker. */
export const EMPHASIS_MS = 700;

export interface Toast {
  /** Bumped per toast, so a new toast restarts the timer even with the same text. */
  seq: number;
  message: string;
  /** The toast's one button: Undo, or Show (a long run's results, UX6). */
  action: { label: string; run: () => void } | null;
  /** Called once the toast is on screen (an account's notes are then marked as seen). */
  shown: (() => void) | null;
}

export type SnapshotMode = 'copy' | 'download';

/** Where the notification centre keeps a toast (UT4): set by `main.tsx`, none in unit tests. */
let keeper: ((title: string, view: View) => void) | null = null;
export function keepToasts(keep: typeof keeper): void {
  keeper = keep;
}

/** A screen to watch (NT2): its groups and its symbols. */
export interface WatcherSeed {
  title: string;
  filters: Schemas['ScreenFilters'];
  scope: Schemas['WatchScope'];
}

/** What the Create watcher dialog starts from: a screen, or a watcher to edit a copy of (LK13). */
export type WatcherStart = WatcherSeed | Alert;

/** A question before an action (Settings › General › Confirm: Always, DEF3). */
export interface Ask {
  title: string;
  message: string;
  /** Verb-first, e.g. "Remove RSI 14". */
  confirmLabel: string;
  run: () => void;
  /** A second way to go on (LP5: remove a drawing, keep its alert). */
  alternative?: { label: string; run: () => void };
}

/** `openLearn(\`${PAGE_PREFIX}${slug}\`)` opens a learn page without its indicator on the chart. */
export const PAGE_PREFIX = 'page:';

/** What the right side panel shows. */
export type View =
  | 'chart'
  | 'markets'
  | 'planner'
  | 'research'
  | 'agents'
  | 'calendar'
  | 'screener'
  | 'board'
  | 'portfolio'
  | 'today'
  | 'wall'
  | 'day'
  | 'symbol'
  | 'status'
  | 'alerts';

/** The views in the switch's order, then the calendar (the rail's, LP1), the screener (LP9), the
 *  Watch board (NT6) and the real portfolio (XY12): Alt+Shift+1–9 go to them (UX5); then Today
 *  (UT5) and the wall of charts (WV4), of the rail and the palette only, and a day's page (WV6),
 *  which its links open: its "tab" is the day, 'YYYY-MM-DD'; last a symbol's page and the background
 *  services' status (DH8), of the top bar's dot; then the alerts' page, the phone's alone (PH3: the
 *  computer has their panel). */
export const VIEW_ORDER: readonly View[] = [
  'chart',
  'markets',
  'research',
  'planner',
  'agents',
  'calendar',
  'screener',
  'board',
  'portfolio',
  'today',
  'wall',
  'day',
  'symbol',
  'status',
  'alerts',
];

export const SIDEBAR_TABS = [
  'watchlist',
  'alerts',
  'scan',
  'desk',
  'objects',
  'data',
  'gaps',
  'stats',
  'forecast',
  'volatility',
  'tradeplan',
  'equity',
  'risk',
  'regime',
  'plane',
  'schematic',
  'news',
  'strategy',
  'quality',
  'chat',
] as const;
export type SidebarTab = (typeof SIDEBAR_TABS)[number];

/** The modal dialogs; at most one is open, so they can never stack. */
export type Modal =
  | 'symbols'
  | 'symbolPage'
  | 'compare'
  | 'period'
  | 'indicators'
  | 'interval'
  | 'shortcuts'
  | 'palette'
  | 'settings'
  | 'layouts'
  | 'layoutRename'
  | 'layoutCopy'
  | 'watchlistAdd'
  | 'watchlistNew'
  | 'watchlistRename'
  | 'watchlistDelete'
  | 'sectionAdd'
  | 'sectionRename'
  | 'learnIndex'
  | 'removeIndicators'
  | 'removeDrawings'
  | 'removeEverything'
  | 'synthetic'
  | 'syntheticDelete'
  | 'symbolNote'
  | 'taseSearch'
  | 'alert'
  | 'pickedAlerts'
  | 'pickedList'
  | 'watcher'
  | 'sale'
  | 'templateSave'
  | 'templateRename'
  | 'chartBackdrop';

/** Commands the palette lists under Recent (FL1). */
const RECENT_COMMANDS = 5;

const matches = (query: string) =>
  typeof window.matchMedia === 'function' && window.matchMedia(query).matches;
/** The docked panel splits from 1100 px wide (UT3). */
const canSplit = () => !matches(NO_SPLIT_QUERY);

/** The side panel shows `tab` now: open on it, or (docked, from 1100 px) with it below. */
export function showsTab(
  s: Pick<UiState, 'watchlist' | 'sidebarTab' | 'sidebarBelow'>,
  tab: SidebarTab,
): boolean {
  const narrow = matches(NARROW_QUERY);
  if (!(narrow ? s.watchlist.floating : s.watchlist.docked)) return false;
  return s.sidebarTab === tab || (!narrow && canSplit() && s.sidebarBelow === tab);
}

/** A holding to try a sale of: its symbol as the chart names it (another account may have typed
 *  another name of it), and its row (`holdingId`) when one was clicked. */
export interface SaleOf {
  symbol: string;
  row?: string;
}

/** Transient UI state: which overlay is open. Only the side panel's tabs and whether it is docked
 *  open survive a reload (UX8). */
export interface UiState {
  /** What fills the window under the top bar: the chart, the home-vs-market planner, or the
   *  research pages (sectors, E2). */
  view: View;
  setView: (view: View) => void;
  /** The open modal dialog, or null. */
  modal: Modal | null;
  /** Text the symbol search opens with (the key typed on the chart); for the synthetic symbol
   *  dialog, the symbol to edit ('' creates one); for the note dialog, the noted symbol; for
   *  Create alert, the symbol a list's menu was opened on ('' the chart's, FL1). */
  symbolSeed: string;
  /** Open a modal (replacing any other); `symbolSeed` for the symbol search. */
  openModal: (modal: Modal, symbolSeed?: string) => void;
  /** The drawing the Create alert dialog opens on (LP5), or null. */
  alertDrawing: string | null;
  /** Create alert on a drawing's line (LP5). */
  openDrawingAlert: (id: string) => void;
  /** What else the alert dialog opens with (QW3): the level right-clicked on the chart, or the
   *  price alert whose line is edited; or null. */
  alertSeed: number | Alert | null;
  openAlert: (seed: number | Alert) => void;
  /** What the Create watcher dialog opens with (Watch this screen, NT2; Edit a copy), or null. */
  watcherSeed: WatcherStart | null;
  openWatcher: (seed?: WatcherStart) => void;
  /** The symbols picked in a list (WV3) that its dialog, alerts or a new watchlist, is for. */
  pickedSymbols: readonly string[];
  openPicked: (modal: 'pickedAlerts' | 'pickedList', symbols: readonly string[]) => void;
  /** The holding whose sale is tried out (RM1): of the first account that holds it without one. */
  sale: SaleOf | null;
  openSale: (sale: SaleOf) => void;
  /** The chart (its place in the grid) whose own background is being picked (ER5). */
  backdropSlot: number;
  openChartBackdrop: (slot: number) => void;
  /** Close `modal` if it is the open one. */
  closeModal: (modal: Modal) => void;
  /** Instance whose settings panel is open, or null. */
  settingsFor: string | null;
  openSettings: (uid: string | null) => void;
  /** Instance whose learn drawer is open, or null (one side panel at a time). */
  learnFor: string | null;
  /** Bumped by every openLearn, so following the same link twice scrolls again. */
  learnNav: number;
  openLearn: (uid: string | null) => void;
  /** Drawing whose settings panel is open, or null. */
  drawingSettingsFor: string | null;
  openDrawingSettings: (id: string | null) => void;
  /** Indicator whose legend row is hovered or focused: its lines stand out, the others dim. */
  legendFocus: string | null;
  setLegendFocus: (uid: string | null) => void;
  /** Why the log, % and indexed scales are off on the active chart (a spread at or below zero,
   *  LP7), or null. */
  scaleLock: string | null;
  setScaleLock: (why: string | null) => void;
  /** Indicator just added: drawn thicker for EMPHASIS_MS (ChartArea clears it). */
  emphasis: string | null;
  setEmphasis: (uid: string | null) => void;
  /** Forget panels, hover focus and emphasis of removed indicators (one uid, or all). */
  forgetIndicator: (uid?: string) => void;
  /** The right panel: open (docked on a wide window, floating below 1024 px, closed by default)
   *  and its tab. */
  watchlist: { docked: boolean; floating: boolean };
  sidebarTab: SidebarTab;
  /** The tab under it in a split docked panel (UT3), or null; never `sidebarTab`. Shown only
   *  from 1100 px wide. */
  sidebarBelow: SidebarTab | null;
  /** A widget button: open the panel on `tab`, or close it when it already shows `tab` (the
   *  lower tab too). `below` (Shift): put `tab` under the open one, or take it away. */
  showSidebar: (tab: SidebarTab, narrow: boolean, below?: boolean) => void;
  /** Open the panel on `tab` (never closes it), floating or docked by the window's width. */
  openSidebar: (tab: SidebarTab) => void;
  /** Show `tab` under the open one (Open below), or take the lower tab away (null). */
  setSidebarBelow: (tab: SidebarTab | null) => void;
  closeFloatingWatchlist: () => void;
  /** The question asked before an action, or null (`askFirst`). */
  ask: Ask | null;
  setAsk: (ask: Ask | null) => void;
  toast: Toast | null;
  /** A toast; one with Undo is also kept in the notification centre (UT4). */
  showToast: (message: string, undo?: () => void, shown?: () => void) => void;
  /** A failure's toast, kept in the notification centre (UT4). */
  showError: (message: string) => void;
  /** The Settings section the dialog opens on (a notification's link, UT4), or null. */
  settingsSection: string | null;
  openSettingsSection: (section: string) => void;
  /** Chart image asked for (toolbar, palette, context menu, Alt+S); `seq` makes each one new. */
  snapshot: { seq: number; mode: SnapshotMode } | null;
  requestSnapshot: (mode: SnapshotMode) => void;
  dismissToast: () => void;
  /** The Equity compare panel's "Pick on chart": the next click on a bar sets its purchase day
   *  (Esc cancels; drawing waits meanwhile). */
  equityPick: boolean;
  setEquityPick: (on: boolean) => void;
  /** The chat drawer over a page (XY8): on the chart the chat is the side panel's tab. */
  chatOver: boolean;
  /** Ctrl+/ and the top bar's button: the chat's tab on the chart, the drawer on a page. */
  toggleChat: (narrow: boolean) => void;
  /** The Anchored VWAP pick (the toolbar's tool, or a settings panel's "Pick on chart"): the next
   *  click on a bar anchors a new AVWAP (`uid` null) or that one there; null when not picking. */
  anchorPick: { uid: string | null } | null;
  setAnchorPick: (pick: { uid: string | null } | null) => void;
  /** A toast with a button of its own name (Show), not Undo; kept in the notification centre. */
  showAction: (message: string, label: string, run: () => void) => void;
  /** Numbers the intents below: never reused, so one cleared after use cannot look taken. */
  goSeq: number;
  /** Where Agents goes next (UX6): a tab and a model there; consumed by the tab that opens. */
  agentsGo: AgentsGo | null;
  openAgents: (go: Omit<AgentsGo, 'seq'>) => void;
  /** Each page's tab (UX9: the pages read it, the address follows it; `usePageTab` reads it). */
  pageTabs: Partial<Record<View, string>>;
  /** The view and tabs the last visit ended on (kept in this browser), for Settings › General's
   *  "Last view" and "Last tab" (DEF3). */
  last: { view: View; pageTabs: Partial<Record<View, string>> };
  setPageTab: (view: View, tab: string) => void;
  /** Go to a page on a tab (UX6: a run's Show, an error's field). */
  openPage: (view: View, tab: string) => void;
  /** The palette's last commands by id, newest first (FL1): kept in this browser, a habit like the
   *  last view and not a setting. */
  recentCommands: string[];
  noteCommand: (id: string) => void;
  /** The sector Sectors › Returns opens and scrolls to (UX6), consumed once shown. */
  sectorFocus: string | null;
  openSector: (sector: string) => void;
  /** The row a chart's marker opens (LP2): read by the place it names, which shows it. */
  rowGo: RowGo | null;
  openRow: (go: RowTarget) => void;
}

/** A marker's row (LP2): a decision of the journal (Trade plan › Journal), a paper account's
 *  journal row (Agents › Accounts; null: the account itself, BT4), or the calendar's month
 *  ('YYYY-MM'). From Ctrl+K (WV3): a watcher of the Alerts tab, or a section of a Portfolio tab. */
export type RowTarget =
  | { place: 'journal'; id: string }
  | { place: 'account'; id: string; row: number | null }
  | { place: 'calendar'; id: string }
  | { place: 'watcher'; id: string }
  | { place: 'portfolio'; id: string; tab: string };
export type RowGo = RowTarget & { seq: number };

/** Agents' next place: Recommendations on a model, or Accounts with its start panel on one. */
export interface AgentsGo {
  seq: number;
  tab: 'recommendations' | 'accounts';
  model: string;
}

/** A modal dialog is open or a page covers the chart: the chart's hotkeys stay quiet. */
export function selectModalOpen(s: UiState): boolean {
  return s.modal !== null || s.ask !== null || s.view !== 'chart';
}

export const useUiStore = create<UiState>()(
  persist(
    (set, get) => ({
      view: 'chart',
      setView: (view) => {
        // A learn page is opened from where it is read: it does not follow to the other view.
        set({ view, learnFor: null });
      },
      modal: null,
      symbolSeed: '',
      openModal: (modal, symbolSeed = '') => {
        set({
          modal,
          symbolSeed,
          alertDrawing: null,
          alertSeed: null,
          watcherSeed: null,
          settingsSection: null,
        });
      },
      watcherSeed: null,
      openWatcher: (seed) => {
        set({ modal: 'watcher', watcherSeed: seed ?? null, alertDrawing: null });
      },
      pickedSymbols: [],
      openPicked: (modal, symbols) => {
        set({ modal, pickedSymbols: symbols });
      },
      sale: null,
      openSale: (sale) => {
        set({ modal: 'sale', sale });
      },
      backdropSlot: 0,
      openChartBackdrop: (slot) => {
        set({ modal: 'chartBackdrop', backdropSlot: slot });
      },
      alertDrawing: null,
      openDrawingAlert: (id) => {
        set({ modal: 'alert', alertDrawing: id, alertSeed: null, symbolSeed: '' });
      },
      alertSeed: null,
      openAlert: (seed) => {
        set({ modal: 'alert', alertDrawing: null, alertSeed: seed, symbolSeed: '' });
      },
      closeModal: (modal) => {
        set((s) => (s.modal === modal ? { modal: null } : s));
      },
      settingsFor: null,
      openSettings: (uid) => {
        set(
          uid === null
            ? { settingsFor: null }
            : { settingsFor: uid, learnFor: null, drawingSettingsFor: null },
        );
      },
      learnFor: null,
      learnNav: 0,
      openLearn: (uid) => {
        set((s) =>
          uid === null
            ? { learnFor: null }
            : {
                learnFor: uid,
                learnNav: s.learnNav + 1,
                settingsFor: null,
                drawingSettingsFor: null,
              },
        );
      },
      drawingSettingsFor: null,
      openDrawingSettings: (id) => {
        set(
          id === null
            ? { drawingSettingsFor: null }
            : { drawingSettingsFor: id, settingsFor: null, learnFor: null },
        );
      },
      scaleLock: null,
      setScaleLock: (why) => {
        set({ scaleLock: why });
      },
      legendFocus: null,
      setLegendFocus: (uid) => {
        set({ legendFocus: uid });
      },
      emphasis: null,
      setEmphasis: (uid) => {
        set({ emphasis: uid });
      },
      forgetIndicator: (uid) => {
        // Forgetting every indicator keeps a learn page opened from the index (it needs none).
        const gone = (current: string | null) =>
          current === uid || (uid === undefined && !current?.startsWith(PAGE_PREFIX))
            ? null
            : current;
        set((s) => ({
          settingsFor: gone(s.settingsFor),
          learnFor: gone(s.learnFor),
          legendFocus: gone(s.legendFocus),
          emphasis: gone(s.emphasis),
        }));
      },
      watchlist: { docked: true, floating: false },
      sidebarTab: 'watchlist',
      sidebarBelow: null,
      showSidebar: (tab, narrow, below = false) => {
        set(({ watchlist: w, sidebarTab, sidebarBelow }) => {
          const split = !narrow && w.docked && canSplit();
          if (split && (below || tab === sidebarBelow)) {
            if (tab === sidebarTab) return {};
            return { sidebarBelow: tab === sidebarBelow ? null : tab };
          }
          const open = !((narrow ? w.floating : w.docked) && sidebarTab === tab);
          return {
            sidebarTab: tab,
            sidebarBelow: sidebarBelow === tab ? null : sidebarBelow,
            watchlist: narrow ? { ...w, floating: open } : { ...w, docked: open },
          };
        });
      },
      openSidebar: (tab) => {
        if (tab === 'alerts' && onPhone()) {
          get().setView('alerts'); // a page of its own there
          return;
        }
        const narrow = matches(NARROW_QUERY) || onPhone(); // over the chart, on a tablet too
        set(({ watchlist: w, sidebarBelow }) => {
          // Already shown under the open tab.
          if (!narrow && w.docked && canSplit() && tab === sidebarBelow) return {};
          return {
            sidebarTab: tab,
            sidebarBelow: sidebarBelow === tab ? null : sidebarBelow,
            watchlist: narrow ? { ...w, floating: true } : { ...w, docked: true },
          };
        });
      },
      setSidebarBelow: (tab) => {
        set(({ sidebarTab }) => (tab === sidebarTab ? {} : { sidebarBelow: tab }));
      },
      closeFloatingWatchlist: () => {
        set(({ watchlist: w }) => ({ watchlist: { ...w, floating: false } }));
      },
      ask: null,
      setAsk: (ask) => {
        set({ ask });
      },
      toast: null,
      showToast: (message, undo, shown) => {
        if (undo !== undefined) keeper?.(message, get().view);
        set((s) => ({
          toast: {
            seq: (s.toast?.seq ?? 0) + 1,
            message,
            action: undo === undefined ? null : { label: 'Undo', run: undo },
            shown: shown ?? null,
          },
        }));
      },
      showError: (message) => {
        get().showToast(message);
        keeper?.(message, get().view);
      },
      settingsSection: null,
      openSettingsSection: (section) => {
        set({ modal: 'settings', settingsSection: section, alertDrawing: null, watcherSeed: null });
      },
      snapshot: null,
      requestSnapshot: (mode) => {
        set((s) => ({ snapshot: { seq: (s.snapshot?.seq ?? 0) + 1, mode } }));
      },
      dismissToast: () => {
        set({ toast: null });
      },
      equityPick: false,
      setEquityPick: (on) => {
        set({ equityPick: on });
      },
      chatOver: false,
      toggleChat: (narrow) => {
        if (get().view === 'chart') get().showSidebar('chat', narrow);
        else set(({ chatOver }) => ({ chatOver: !chatOver }));
      },
      anchorPick: null,
      setAnchorPick: (pick) => {
        set({ anchorPick: pick });
      },
      showAction: (message, label, run) => {
        keeper?.(message, get().view);
        set((s) => ({
          toast: { seq: (s.toast?.seq ?? 0) + 1, message, action: { label, run }, shown: null },
        }));
      },
      goSeq: 0,
      agentsGo: null,
      openAgents: (go) => {
        set((s) => ({
          goSeq: s.goSeq + 1,
          agentsGo: { ...go, seq: s.goSeq + 1 },
          pageTabs: { ...s.pageTabs, agents: go.tab },
          view: 'agents',
          learnFor: null,
        }));
      },
      pageTabs: {},
      last: { view: 'chart', pageTabs: {} },
      setPageTab: (view, tab) => {
        set((s) => (s.pageTabs[view] === tab ? s : { pageTabs: { ...s.pageTabs, [view]: tab } }));
      },
      openPage: (view, tab) => {
        set((s) => ({ pageTabs: { ...s.pageTabs, [view]: tab }, view, learnFor: null }));
      },
      rowGo: null,
      openRow: (go) => {
        set((s) => {
          const rowGo: RowGo = { ...go, seq: s.goSeq + 1 };
          if (go.place === 'journal' || go.place === 'watcher') {
            return { goSeq: rowGo.seq, rowGo, view: 'chart' };
          }
          const [view, tabs] =
            go.place === 'account'
              ? (['agents', { ...s.pageTabs, agents: 'accounts' }] as const)
              : go.place === 'portfolio'
                ? (['portfolio', { ...s.pageTabs, portfolio: go.tab }] as const)
                : (['calendar', s.pageTabs] as const);
          return { goSeq: rowGo.seq, rowGo, view, pageTabs: tabs, learnFor: null };
        });
        if (go.place === 'journal') useUiStore.getState().openSidebar('tradeplan');
        if (go.place === 'watcher') useUiStore.getState().openSidebar('alerts');
      },
      recentCommands: [],
      noteCommand: (id) => {
        set((s) => ({
          recentCommands: [id, ...s.recentCommands.filter((c) => c !== id)].slice(
            0,
            RECENT_COMMANDS,
          ),
        }));
      },
      sectorFocus: null,
      openSector: (sector) => {
        set((s) => ({
          sectorFocus: sector,
          pageTabs: { ...s.pageTabs, research: 'returns' },
          view: 'research',
          learnFor: null,
        }));
      },
    }),
    {
      name: 'chartlab.ui',
      version: 1,
      storage: chartStorage({ first: false }),
      partialize: (s) => ({
        sidebarTab: s.sidebarTab,
        sidebarBelow: s.sidebarBelow,
        docked: s.watchlist.docked,
        view: s.view,
        pageTabs: s.pageTabs,
        recentCommands: s.recentCommands,
      }),
      merge: (persisted, current) => {
        const p = isRecord(persisted) ? persisted : {};
        const tab = SIDEBAR_TABS.find((t) => t === p['sidebarTab']) ?? current.sidebarTab;
        const below = SIDEBAR_TABS.find((t) => t === p['sidebarBelow'] && t !== tab) ?? null;
        const docked = typeof p['docked'] === 'boolean' ? p['docked'] : current.watchlist.docked;
        const tabs = isRecord(p['pageTabs']) ? p['pageTabs'] : {};
        const commands: unknown[] = Array.isArray(p['recentCommands']) ? p['recentCommands'] : [];
        const last = {
          view: VIEW_ORDER.find((v) => v === p['view']) ?? 'chart',
          pageTabs: Object.fromEntries(
            VIEW_ORDER.flatMap((v) => (typeof tabs[v] === 'string' ? [[v, tabs[v]]] : [])),
          ),
        };
        return {
          ...current,
          sidebarTab: tab,
          sidebarBelow: below,
          watchlist: { ...current.watchlist, docked },
          recentCommands: commands.filter((c) => typeof c === 'string').slice(0, RECENT_COMMANDS),
          last,
        };
      },
    },
  ),
);
