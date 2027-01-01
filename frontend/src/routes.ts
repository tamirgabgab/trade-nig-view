import { PROFILE_IDS, type ProfileId } from './api/strategies.ts';
import { localToday } from './components/lessonsView.ts';
import { onPhone } from './store/onPhone.ts';
import { useProfileStore } from './store/profileStore.ts';
import { useUiStore, VIEW_ORDER, type View } from './store/uiStore.ts';

/**
 * Hash routes (UX9, ADR 0112): `#/<view>[/<tab>[/<profile>]]`, e.g. `#/agents/accounts/long_term`.
 * The address names the view, its page's tab and, in Agents' profile tabs, the shared profile;
 * a day's page has its day there (`#/day/2026-11-19`, WV6), a symbol's its symbol (`#/symbol/BRK%2FB`,
 * WV7; with none it is the chart's);
 * the chart's symbol and side panel are not in it (the layout and `uiStore` keep them). A view or
 * a tab pushes a history entry, a profile replaces it. On load the address wins over the kept
 * state. A modal dialog or an Agents side panel adds an entry of its own (`useBackCloses`), so
 * the first Back closes it and stays in place. Each entry lists the overlays open at it: Back
 * closes those its entry does not list (an overlay still closing when a view was pushed, the
 * palette's, does not make the next one need two Backs).
 */

/** Each page's tabs: the id the code uses, and the name on screen (its slug in the address). */
export const PAGE_TABS = {
  research: [
    ['returns', 'Returns'],
    ['map', 'Map'],
    ['strength', 'Relative strength'],
    ['correlation', 'Correlation'],
    ['rotation', 'Rotation'],
    ['breadth', 'Breadth'],
    ['residuals', 'Residuals'],
    ['portfolio', 'Portfolio'],
    ['etfs', 'ETF lab'],
    ['relations', 'Relations'],
    ['universe', 'Universe'],
    ['events', 'Events'],
  ],
  planner: [
    ['market', 'Market'],
    ['hindsight', 'Hindsight'],
    ['home', 'Apartment'],
    ['mortgage', 'Mortgage'],
    ['compare', 'Compare'],
    ['withdraw', 'Withdraw'],
    ['equity', 'Equity'],
    ['track', 'Track'],
  ],
  agents: [
    ['home', 'Home'],
    ['recommendations', 'Recommendations'],
    ['ranking', 'Ranking'],
    ['accounts', 'Accounts'],
    ['research', 'Research agent'],
    ['paper', 'Paper agents'],
    ['reviews', 'Reviews'],
  ],
  portfolio: [
    ['holdings', 'Holdings'],
    ['performance', 'Performance'],
    ['decisions', 'Decisions'],
    ['allocation', 'Allocation'],
    ['risk', 'Risk'],
    ['stress', 'Stress'],
    ['income', 'Income & tax'],
    ['worth', 'Net worth'],
    ['goals', 'Goals'],
  ],
} as const;
type TabbedView = keyof typeof PAGE_TABS;
export type PageTab<V extends TabbedView> = (typeof PAGE_TABS)[V][number][0];

/** The Agents tabs that show the shared profile: it goes in their address. */
const PROFILE_TABS: readonly string[] = ['recommendations', 'accounts', 'reviews'];
/** The addresses of tabs that moved (BT5), as their words were. */
const MOVED: Record<string, string> = {
  'agents/stages': 'agents/home',
  'sectors/agent': 'agents/research',
  'research/agent': 'agents/research',
};
/** A view's word in the address: the name on screen (Research is "Sectors", UX5). */
const VIEW_SLUG: Record<View, string> = {
  chart: 'chart',
  markets: 'markets',
  research: 'sectors',
  planner: 'planner',
  agents: 'agents',
  calendar: 'calendar',
  screener: 'screener',
  board: 'board',
  portfolio: 'portfolio',
  today: 'today',
  wall: 'wall',
  day: 'day',
  symbol: 'symbol',
  status: 'status',
  alerts: 'alerts',
};
/** A view's name on screen: the window's title, the start-up view, the palette (FL1, ADR 0245). */
export const VIEW_NAME: Record<View, string> = {
  chart: 'Chart',
  markets: 'Markets',
  research: 'Sectors',
  planner: 'Planner',
  agents: 'Agents',
  calendar: 'Calendar',
  screener: 'Screener',
  board: 'Watch board',
  portfolio: 'Portfolio',
  today: 'Today',
  wall: 'Wall',
  day: 'Day',
  symbol: 'Symbol',
  status: 'Status',
  alerts: 'Alerts',
};

const slug = (name: string) => name.toLowerCase().replaceAll(' & ', '-').replaceAll(' ', '-');
const tabbed = (view: View): view is TabbedView => view in PAGE_TABS;

/** The page's tab on screen: the kept one, or its first. */
export function pageTab<V extends TabbedView>(view: V, kept: string | undefined): PageTab<V> {
  const tabs: readonly (readonly [PageTab<V>, string])[] = PAGE_TABS[view];
  const [first] = PAGE_TABS[view][0] as readonly [PageTab<V>, string];
  return tabs.find(([id]) => id === kept)?.[0] ?? first;
}

/** The page's tab on screen, as a hook. */
export function usePageTab<V extends TabbedView>(view: V): PageTab<V> {
  return pageTab(
    view,
    useUiStore((s) => s.pageTabs[view]),
  );
}

export interface Route {
  view: View;
  tab: string | null;
  profile: ProfileId | null;
}

/** The address of a place. */
export function formatRoute({ view, tab, profile }: Route): string {
  const parts = [VIEW_SLUG[view]];
  if (tabbed(view)) {
    const id = pageTab(view, tab ?? undefined);
    parts.push(slug(PAGE_TABS[view].find(([each]) => each === id)?.[1] ?? id));
    if (view === 'agents' && PROFILE_TABS.includes(id) && profile !== null) parts.push(profile);
  }
  if (view === 'day') parts.push(tab ?? localToday());
  if (view === 'symbol' && tab !== null) parts.push(encodeURIComponent(tab));
  return `#/${parts.join('/')}`;
}

/** A real date as 'YYYY-MM-DD'. */
const isDay = (text: string) => {
  const at = /^\d{4}-\d\d-\d\d$/.test(text) ? Date.parse(text) : NaN;
  return !Number.isNaN(at) && new Date(at).toISOString().startsWith(text);
};

/** The symbol an address names; null: none, or an address typed with a broken escape. */
const symbolIn = (text: string) => {
  try {
    return decodeURIComponent(text).trim() || null;
  } catch {
    return null;
  }
};

/** The place an address names, or null when it names none (`#/research` reads as Sectors). */
export function parseRoute(hash: string): Route | null {
  const path = hash.replace(/^#\/?/, '');
  const [name, tabName, profileName] = (MOVED[path] ?? path).split('/');
  const view = VIEW_ORDER.find((v) => VIEW_SLUG[v] === name || v === name);
  if (view === undefined || (view === 'alerts' && !onPhone())) return null;
  const tab = tabbed(view)
    ? (PAGE_TABS[view].find(([id, label]) => slug(label) === tabName || id === tabName)?.[0] ??
      null)
    : view === 'symbol'
      ? symbolIn(tabName ?? '')
      : view === 'day' && tabName !== undefined && isDay(tabName)
        ? tabName
        : null;
  const profile = PROFILE_IDS.find((p) => p === profileName) ?? null;
  return { view, tab, profile };
}

/** Where the app is now. */
function current(): Route {
  const { view, pageTabs } = useUiStore.getState();
  return { view, tab: pageTabs[view] ?? null, profile: useProfileStore.getState().profile };
}

interface Entry {
  key: number;
  /** The overlays open at this entry (none: a place). */
  open: number[];
}
interface Overlay {
  key: number;
  close: () => void;
  /** Its entry is in the history (a push waiting behind a Back is not yet). */
  pushed: boolean;
}

/** Unique across reloads: an entry left by an earlier load never takes a new overlay's key. */
let seq = Date.now();
/** The open overlays, the newest last. */
const overlays: Overlay[] = [];
/** A Back of ours is on its way: history writes wait for its popstate. */
let backing = false;
/** Our Back's popstate came after the fallback had let the writes go: it is still ours. */
let late = false;
let waiting: (() => void)[] = [];
let backTimer: number | undefined;
/** Applying an address to the stores: their change is not written back. */
let applying = false;
let started = false;
/** An address named the profile: Agents keeps it (no move to the newest model's, UX6). */
let linkedProfile = false;

const entry = (): Entry | null => {
  const state: unknown = window.history.state;
  return typeof state === 'object' && state !== null && 'key' in state && 'open' in state
    ? (state as Entry)
    : null;
};
const openKeys = () => overlays.map((o) => o.key);

function later(write: () => void) {
  if (backing) waiting.push(write);
  else write();
}

function back() {
  backing = true;
  window.history.back();
  // A browser that never answers (a test's DOM) does not hold the writes forever.
  backTimer = window.setTimeout(() => {
    late = true;
    settle();
  }, 2000);
}

function settle() {
  window.clearTimeout(backTimer);
  backing = false;
  const queued = waiting;
  waiting = [];
  for (const write of queued) later(write);
}

/** The stores changed: the address follows (push for a view or a tab, replace for a profile). */
function write() {
  if (applying || !started) return;
  later(() => {
    const next = formatRoute(current());
    if (next === window.location.hash) return;
    const was = parseRoute(window.location.hash);
    const now = parseRoute(next);
    if (was !== null && now !== null && was.view === now.view && was.tab === now.tab) {
      window.history.replaceState(window.history.state, '', next);
    } else {
      window.history.pushState({ key: ++seq, open: openKeys() } satisfies Entry, '', next);
    }
  });
}

let charted: () => string | null = () => null;

/** Show the place an address names (the address wins over the kept state). */
function apply(hash: string) {
  const route = parseRoute(hash);
  if (route !== null) {
    applying = true;
    const ui = useUiStore.getState();
    // A symbol's page with none in its address is the chart's symbol, from then on by its name.
    // A day's with none (or an impossible one) is today's, not the last one seen.
    const none = route.view === 'symbol' ? charted() : route.view === 'day' ? localToday() : null;
    const tab = route.tab ?? none;
    if (tab !== null) ui.setPageTab(route.view, tab);
    if (ui.view !== route.view) ui.setView(route.view);
    if (route.profile !== null) {
      useProfileStore.getState().setProfile(route.profile);
      linkedProfile = true;
    }
    applying = false;
  }
  // An unknown or partial address becomes the place's own.
  const own = formatRoute(current());
  if (own !== window.location.hash || entry() === null) {
    window.history.replaceState(entry() ?? ({ key: ++seq, open: [] } satisfies Entry), '', own);
  }
}

/** The address of the entry Back landed on follows the stores (a profile picked meanwhile). */
function own() {
  const next = formatRoute(current());
  if (next !== window.location.hash) window.history.replaceState(window.history.state, '', next);
}

function onPop() {
  if (backing || late) {
    late = false;
    settle();
    later(own);
    return;
  }
  // Back past an overlay's entry closes it (the newest first) and stays in place. An address
  // typed over one closes it too, and is shown: its entry is not ours yet.
  const typed = entry() === null;
  const open = entry()?.open ?? [];
  const closing = overlays.filter((o) => !open.includes(o.key)).reverse();
  if (closing.length > 0) {
    for (const o of closing) overlays.splice(overlays.indexOf(o), 1);
    // First, as a close changes the stores and the address follows them.
    if (typed) apply(window.location.hash);
    for (const o of closing) o.close();
    own();
    return;
  }
  apply(window.location.hash);
}

/** Whether an address named the profile since the last call (it is taken once). */
export function takeLinkedProfile(): boolean {
  const was = linkedProfile;
  linkedProfile = false;
  return was;
}

/** Start following the address (once, from the shell); returns the stop. `chartSymbol`: the
 *  chart's symbol now (its store reads this module, so it is given and not imported). */
export function startRouter(chartSymbol: () => string | null = () => null): () => void {
  started = true;
  charted = chartSymbol;
  // A reload over an overlay's entry: no overlay is open now.
  window.history.replaceState({ key: ++seq, open: [] } satisfies Entry, '', window.location.hash);
  if (window.location.hash === '') {
    window.history.replaceState(window.history.state, '', formatRoute(current()));
  } else {
    apply(window.location.hash);
  }
  const stopUi = useUiStore.subscribe(write);
  const stopProfile = useProfileStore.subscribe(write);
  window.addEventListener('popstate', onPop);
  return () => {
    started = false;
    overlays.length = 0;
    waiting = [];
    backing = false;
    late = false;
    window.clearTimeout(backTimer);
    stopUi();
    stopProfile();
    window.removeEventListener('popstate', onPop);
  };
}

/**
 * An overlay opened (a modal dialog, an Agents side panel): an entry of its own, so Back closes
 * it. Returns its release, for when it closes by itself (Esc, ×): its entry is taken back when it
 * is still the current one (after a move elsewhere it stays, a step that changes nothing).
 */
export function openOverlay(close: () => void): () => void {
  if (!started) return () => undefined;
  const overlay: Overlay = { key: ++seq, close, pushed: false };
  overlays.push(overlay);
  later(() => {
    if (!overlays.includes(overlay)) return;
    overlay.pushed = true;
    const state: Entry = { key: overlay.key, open: openKeys() };
    window.history.pushState(state, '', window.location.hash);
  });
  return () => {
    const at = overlays.indexOf(overlay);
    if (at === -1) return;
    overlays.splice(at, 1);
    if (overlay.pushed && entry()?.key === overlay.key) later(back);
  };
}
