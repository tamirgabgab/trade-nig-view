import { sanitizeNewsKnobs } from '../components/newsView.ts';
import { sanitizeOddsKnobs } from '../components/oddsView.ts';
import { sanitizeJournalKnobs } from '../components/journalView.ts';
import { sanitizeDeskKnobs } from '../desk/deskSettings.ts';
import { sanitizeWhyKnobs } from '../components/whyView.ts';
import { sanitizeAlertKnobs, sanitizeScan } from '../components/scanView.ts';
import { sanitizeCheck, sanitizeSizing } from '../components/sizingView.ts';
import { ApiError, isRecord } from '../api/client.ts';
import {
  fetchSettings,
  saveSettings,
  type AppSettings,
  type StoredSettings,
} from '../api/settings.ts';
import { chartDefaultsDoc, chartDefaultsOf } from './chartDefaults.ts';
import { sanitizeAgents, sanitizeClaude } from './agentSettings.ts';
import { sanitizePlanner } from './plannerSettings.ts';
import { sanitizeEquity } from './equitySettings.ts';
import { sanitizeBacktests, sanitizeCalculations, withNewRate } from './calcSettings.ts';
import { sanitizeMarketData, sanitizeStorage } from './dataSettings.ts';
import { sanitizeMyDefaults, useMyDefaults, type MyDefaults } from './myDefaultsStore.ts';
import { withInterval, stylesDoc } from './indicatorStore.ts';
import {
  appTools,
  moveOldTools,
  setTools,
  subscribeTools,
  toolsNow,
  type ToolsDoc,
} from './toolsSettings.ts';
import { takeOldMarks } from './newsStore.ts';
import { onPhone } from './onPhone.ts';
import { sanitizePrivacy } from './privacySettings.ts';
import { withPortfolio, type RailItem } from './generalSettings.ts';
import { NOTIFICATION_DEFAULTS, sanitizeNotifications } from './notificationSettings.ts';
import { sanitizePortfolio } from './portfolioSettings.ts';
import { sanitizeQuant } from './quantSettings.ts';
import { sanitizePersisted, useSettingsStore, type SettingsState } from './settingsStore.ts';
import { sanitizePersisted as sanitizeTheme, useThemeStore } from './themeStore.ts';
import { listen, post } from './windowLink.ts';

/**
 * The settings' home is one document in `app.db` (DEF0, ADR 0119); the stores keep a local copy
 * (their old localStorage keys), shown at once so nothing flashes. At start the server's document
 * wins, except the fields changed here before it arrived (they are saved on top); never saved,
 * the local copy is moved in (only when this browser holds one). An unreachable backend is
 * retried. A change is saved a moment later: re-read on a conflict and merged by field, so two
 * windows that changed different settings both keep theirs (the same field: the last save wins);
 * a save that failed otherwise is tried again a little later.
 */

export const SAVE_DELAY_MS = 300;
/** A failed save is tried again after this long (with the changes made meanwhile). */
const RETRY_SAVE_MS = 5000;
/** The local copies a first start moves into the document. */
const OLD_KEYS = ['chartlab.settings', 'chartlab.theme', 'chartlab.myDefaults'];

type Prefs = Omit<SettingsState, 'set'>;

/** The document of these values (the stores' fields in the API's names). */
export function documentOf(
  s: Prefs,
  look: ReturnType<typeof sanitizeTheme>,
  mine: MyDefaults,
  tools: ToolsDoc = appTools(),
): AppSettings {
  const { priceDigits, colorGains, ...numbers } = s.numbers;
  const g = s.general;
  return {
    general: {
      start_view: g.startView,
      start_tabs: g.startTabs,
      agents_newest: g.agentsNewest,
      restore_session: g.restoreSession,
      start_symbol: g.startSymbol,
      start_interval: g.startInterval,
      confirm: g.confirm,
      toast_seconds: g.toastSeconds,
      sounds: g.sounds,
      notify: g.notify,
      rail: g.rail,
      quick_look: g.quickLook,
      strip: g.strip,
      today_seen: g.todaySeen,
      today: g.today,
      planner_seen: g.plannerSeen,
    },
    appearance: {
      theme: look.theme,
      follow_system: look.follow,
      day_theme: look.day,
      night_theme: look.night,
      accent: s.accent,
      text_scale: s.textScale,
      backdrop: s.backdrop,
      page_backdrop: s.pageBackdrop,
      terminal_mode: s.terminalMode,
      watermark: s.watermark,
      pulse: s.pulse,
      heatmap: s.heatmap,
      image_dim: s.imageDim,
      image_blur: s.imageBlur,
      density: s.density,
      motion: s.motion,
      pnl: s.pnl,
      gain_color: s.gainColor,
      loss_color: s.lossColor,
      focus: s.focus,
      font: s.font,
      number_font: s.numberFont,
      chart_text: s.chartText,
      correlation: s.correlation,
      tone: s.tone,
    },
    chart: {
      up_color: s.upColor,
      down_color: s.downColor,
      last_price_line: s.lastPriceLine,
      volume: s.volume,
      quiet_volume: s.quietVolume,
      ...chartDefaultsDoc(s.chart),
    },
    numbers: { ...numbers, price_digits: priceDigits, color_gains: colorGains },
    dates: {
      format: s.dates.format,
      clock: s.dates.clock,
      week_start: s.dates.weekStart,
      seconds: s.dates.seconds,
      relative: s.dates.relative,
      time_zone: s.timeZone,
      ics_event_min: s.dates.icsEventMin,
      ics_months: s.dates.icsMonths,
    },
    currency: s.currency,
    day_trading: {
      setup_history: s.setupHistory,
      session_clock: s.sessionClock,
      exits: s.exits,
      sizing: s.sizing,
      check: s.check,
      scan: s.scan,
      alerts: s.alerts,
      news: s.news,
      probabilities: s.probabilities,
      why: s.why,
      journal: s.journal,
      desk: s.desk,
    },
    market_data: s.marketData,
    storage: s.storage,
    calculations: s.calculations,
    backtests: s.backtests,
    agents: s.agents,
    claude: s.claude,
    planner: s.planner,
    equity: s.equity,
    tools,
    privacy: s.privacy,
    quant: s.quant,
    notifications: s.notifications,
    portfolio: s.portfolio,
    my_defaults: {
      risk: mine.risk,
      setup_history: mine.setup_history,
      exits: mine.exits,
      trade_plan: mine.trade_plan,
      indicators: Object.fromEntries(
        Object.entries(mine.indicators).map(([id, d]) => [
          id,
          { params: d.params, styles: stylesDoc(d.styles), ...withInterval(d.interval) },
        ]),
      ),
      // As the server returns them (null where unset): an unchanged entry is not a change.
      drawings: Object.fromEntries(
        Object.entries(mine.drawings).map(([tool, d]) => [
          tool,
          {
            line_color: d.line_color,
            line_width: d.line_width,
            line_style: d.line_style,
            fill: d.fill ?? null,
            font_size: d.font_size ?? null,
          },
        ]),
      ),
    },
  };
}

/** The app's own defaults: the stores' sanitizers on nothing. */
export const appDefaults = (): AppSettings =>
  documentOf(sanitizePersisted(undefined), sanitizeTheme(undefined), sanitizeMyDefaults({}));

/** The document the stores hold now. */
export const currentDocument = (): AppSettings =>
  documentOf(
    useSettingsStore.getState(),
    useThemeStore.getState(),
    useMyDefaults.getState(),
    toolsNow(),
  );

/** Put `doc` in the stores, each value checked by its store's sanitizer. */
export function setDocument(doc: AppSettings): void {
  const a = doc.appearance;
  const c = doc.chart;
  const n = doc.numbers;
  const g = doc.general;
  useSettingsStore.getState().set(
    sanitizePersisted({
      timeZone: doc.dates.time_zone,
      upColor: c.up_color,
      downColor: c.down_color,
      lastPriceLine: c.last_price_line,
      volume: c.volume,
      quietVolume: c.quiet_volume,
      accent: a.accent,
      textScale: a.text_scale,
      backdrop: a.backdrop,
      pageBackdrop: a.page_backdrop,
      terminalMode: a.terminal_mode,
      watermark: a.watermark,
      pulse: a.pulse,
      heatmap: a.heatmap,
      imageDim: a.image_dim,
      imageBlur: a.image_blur,
      density: a.density,
      motion: a.motion,
      pnl: a.pnl,
      gainColor: a.gain_color,
      lossColor: a.loss_color,
      focus: a.focus,
      font: a.font,
      numberFont: a.number_font,
      chartText: a.chart_text,
      correlation: a.correlation,
      tone: a.tone,
      general: {
        startView: g.start_view,
        startTabs: g.start_tabs,
        agentsNewest: g.agents_newest,
        restoreSession: g.restore_session,
        startSymbol: g.start_symbol,
        startInterval: g.start_interval,
        confirm: g.confirm,
        toastSeconds: g.toast_seconds,
        sounds: g.sounds,
        notify: g.notify,
        rail: g.rail,
        quickLook: g.quick_look,
        strip: g.strip,
        todaySeen: g.today_seen ?? null,
        today: g.today,
        plannerSeen: g.planner_seen ?? [],
      },
      numbers: {
        ...n,
        priceDigits: n.price_digits,
        colorGains: n.color_gains,
      },
      dates: {
        ...doc.dates,
        weekStart: doc.dates.week_start,
        icsEventMin: doc.dates.ics_event_min,
        icsMonths: doc.dates.ics_months,
      },
      currency: doc.currency,
      setupHistory: doc.day_trading.setup_history,
      chart: chartDefaultsOf(c),
      sessionClock: doc.day_trading.session_clock,
      exits: doc.day_trading.exits,
      sizing: sanitizeSizing(doc.day_trading.sizing),
      check: sanitizeCheck(doc.day_trading.check),
      scan: sanitizeScan(doc.day_trading.scan),
      alerts: sanitizeAlertKnobs(doc.day_trading.alerts),
      marketData: sanitizeMarketData(doc.market_data),
      storage: sanitizeStorage(doc.storage),
      news: sanitizeNewsKnobs(doc.day_trading.news),
      probabilities: sanitizeOddsKnobs(doc.day_trading.probabilities),
      why: sanitizeWhyKnobs(doc.day_trading.why),
      journal: sanitizeJournalKnobs(doc.day_trading.journal),
      desk: sanitizeDeskKnobs(doc.day_trading.desk),
      calculations: sanitizeCalculations(doc.calculations),
      backtests: sanitizeBacktests(doc.backtests),
      agents: sanitizeAgents(doc.agents),
      claude: sanitizeClaude(doc.claude),
      planner: sanitizePlanner(doc.planner),
      equity: sanitizeEquity(doc.equity),
      privacy: sanitizePrivacy(doc.privacy),
      quant: sanitizeQuant(doc.quant),
      notifications: sanitizeNotifications(doc.notifications),
      portfolio: sanitizePortfolio(doc.portfolio),
    }),
  );
  useThemeStore.setState(
    sanitizeTheme({
      theme: a.theme,
      follow: a.follow_system,
      day: a.day_theme,
      night: a.night_theme,
    }),
  );
  useMyDefaults.setState(sanitizeMyDefaults(doc.my_defaults));
  setTools(doc.tools);
}

type Flat = Map<string, string>;
/** The maps whose entries the user adds and takes off, a leaf each: the looks of the Logic
 *  analyzer's lanes by rule (an expression's text may hold dots), and the incomes by year (TX5). */
const MAPS = ['tools.lanes.', 'portfolio.incomes_ils.'] as const;
const mapOf = (path: string) => MAPS.find((map) => path.startsWith(map));

/** Every leaf of `doc` by its path ("appearance.theme"), its value as JSON. */
function flatten(doc: unknown, at = '', out: Flat = new Map()): Flat {
  if (typeof doc === 'object' && doc !== null && !Array.isArray(doc)) {
    // A section's object; an entry of my defaults, the default chart and a rule's lanes are one
    // leaf each (saved and forgotten whole: two windows' halves never mix).
    if (at.startsWith('my_defaults.') || at === 'chart.default_chart' || mapOf(at)) {
      out.set(at, JSON.stringify(doc));
    } else for (const [k, v] of Object.entries(doc)) flatten(v, at === '' ? k : `${at}.${k}`, out);
  } else out.set(at, JSON.stringify(doc ?? null));
  return out;
}

/** The paths of `after` whose value differs in `before`. A field only `before` has (one the
 *  backend added before this frontend holds it) is not a change: a save keeps the server's. But
 *  for a map's entry: the page holds all of them, so a missing one was taken off. */
export function changedPaths(before: AppSettings, after: AppSettings): string[] {
  const [a, b] = [flatten(before), flatten(after)];
  return [
    ...[...b].filter(([p, v]) => a.get(p) !== v).map(([p]) => p),
    ...[...a.keys()].filter((p) => mapOf(p) !== undefined && !b.has(p)),
  ];
}

/** `base` with the values of `paths` taken from `from`. */
export function overlay(base: AppSettings, from: AppSettings, paths: string[]): AppSettings {
  const out = structuredClone(base) as Record<string, unknown>;
  const source = flatten(from);
  for (const path of paths) {
    const map = mapOf(path);
    const keys = map ? [...map.split('.', 2), path.slice(map.length)] : path.split('.');
    const last = keys.pop();
    if (last === undefined) continue;
    let node = out;
    for (const key of keys) {
      const next = node[key];
      node[key] = typeof next === 'object' && next !== null ? next : {};
      node = node[key] as Record<string, unknown>;
    }
    const value = source.get(path);
    if (map) Reflect.deleteProperty(node, last); // the rule changed last goes to the end
    if (!map || value !== undefined)
      node[last] = value === undefined ? null : (JSON.parse(value) as unknown);
  }
  return out as AppSettings;
}

let revision: number | null = null;
let synced: AppSettings | null = null;
/** True while the server's document is put in the stores: that is not a change to save. */
let applying = false;
/** Whether the change being made comes from app.db (not the user): startPlace applies only it. */
export const fromServerNow = (): boolean => applying;
let timer: ReturnType<typeof setTimeout> | null = null;
/** Settled once app.db's document is read (a change made before it would win over the server's). */
let loaded: Promise<void>;
let markLoaded: () => void = () => undefined;
const resetLoaded = () => {
  loaded = new Promise((resolve) => {
    markLoaded = resolve;
  });
};
resetLoaded();
export const whenSettingsLoaded = (): Promise<void> => loaded;
let queue: Promise<void> = Promise.resolve();
/** Hide amounts was turned on and app.db does not know yet: kept over a reload, whose document (read
 *  from a server that was silent) would show the amounts again. Turning it off is not kept: lost,
 *  it only hides them (ADR 0254). */
const HIDE_UNSAVED = 'chartlab.hideAmountsUnsaved';

/** The server's document as it is now. */
function adopt(doc: StoredSettings): void {
  revision = doc.revision;
  synced = doc.settings;
  hideKnown();
}

/** Drop the mark once app.db holds the switch as this page does (an old document has no section). */
function hideKnown(): void {
  const { hide_amounts } = sanitizePrivacy(synced?.privacy);
  if (hide_amounts === useSettingsStore.getState().privacy.hide_amounts)
    localStorage.removeItem(HIDE_UNSAVED);
}

function fromServer(doc: AppSettings): void {
  applying = true;
  try {
    setDocument(doc);
  } finally {
    applying = false;
  }
}

/** What a 422 may refuse besides the backup folder: put back to the saved values, not retried. */
const REFUSABLE = ['my_defaults.indicators', 'my_defaults.drawings', 'tools.'];

/** Save the fields changed since the last sync, merged on a conflict (three tries). */
async function save(keepalive = false): Promise<void> {
  for (let attempt = 0; attempt < 3; attempt++) {
    if (revision === null || synced === null) return; // not loaded (offline): the local copy
    if (onPhone()) return; // what is changed there stays there (PH1)
    const local = currentDocument();
    const paths = changedPaths(synced, local);
    if (paths.length === 0) {
      hideKnown();
      return;
    }
    try {
      adopt(await saveSettings(revision, overlay(synced, local, paths), keepalive));
      post({ kind: 'settings' });
      return;
    } catch (error) {
      const folder = local.storage.backup_dir;
      if (
        error instanceof ApiError &&
        error.status === 422 &&
        error.code === 'backup_folder' &&
        folder !== synced.storage.backup_dir
      ) {
        // A second backup folder the disk refuses (an Undo after it was unplugged): the saved one
        // stays, so it never holds up the other settings (DEF5).
        keepSavedFolder(synced.storage.backup_dir ?? null);
        continue;
      }
      // An indicator's my default or a tool option the backend refuses (its registry or limits
      // moved): the saved ones stay, so it never holds up the other settings (DEF10).
      const refused = paths.filter((p) => REFUSABLE.some((r) => p.startsWith(r)));
      if (error instanceof ApiError && error.status === 422 && refused.length > 0) {
        fromServer(overlay(local, synced, refused));
        continue;
      }
      if (!(error instanceof ApiError && error.status === 409)) throw error;
      const latest = await fetchSettings();
      adopt(latest);
      fromServer(overlay(latest.settings, local, paths));
    }
  }
}

/** Another window saved (DH9): its changes come here, under those not saved here yet. */
async function reread(): Promise<void> {
  if (revision === null || synced === null) return; // the first read is still to come
  const latest = await fetchSettings();
  if (latest.revision === revision) return;
  const local = currentDocument();
  const mine = changedPaths(synced, local);
  adopt(latest);
  fromServer(overlay(latest.settings, local, mine));
}

function enqueue(keepalive = false): void {
  // Failed (not a conflict): kept locally, and tried again a little later.
  queue = queue
    .then(() => save(keepalive))
    .catch(() => {
      later(RETRY_SAVE_MS);
    });
}

function later(ms: number): void {
  if (timer !== null) clearTimeout(timer);
  timer = setTimeout(() => {
    timer = null;
    enqueue();
  }, ms);
}

function schedule(): void {
  if (!applying) later(SAVE_DELAY_MS);
}

/** Read the document; the fields changed since `started` (before it arrived) win and are saved. */
async function load(started: AppSettings): Promise<void> {
  const got = await fetchSettings();
  adopt(got);
  const local = currentDocument();
  const changed = changedPaths(started, local);
  // A phone hides and shows them by itself (PH2): the computer's switch is not its own.
  if (onPhone() || localStorage.getItem(HIDE_UNSAVED) !== null)
    changed.push('privacy.hide_amounts');
  if (got.revision > 0) fromServer(overlay(got.settings, local, changed));
  markLoaded();
  // The news marks' switch this browser kept before DEF8 moves in once, as a change of its own.
  if (takeOldMarks()) {
    const { news, set } = useSettingsStore.getState();
    set({ news: { ...news, marks: true } });
  }
  // So do the indicators dialog's picks and the drawing tools' options it kept before DEF10.
  moveOldTools();
  if (
    changed.length > 0 ||
    (got.revision === 0 && OLD_KEYS.some((k) => localStorage.getItem(k) !== null))
  ) {
    enqueue();
  }
}

/** The change waiting to be saved, sent now; resolves when every save queued is done (About's
 *  Copy diagnostics reads the document after it). */
export function savedNow(): Promise<void> {
  if (timer !== null) {
    clearTimeout(timer);
    timer = null;
    enqueue();
  }
  return queue;
}

/**
 * Load the document (retried while the backend is not up: the app runs on the local copy), then
 * save every change; returns the stop function (App's effect).
 */
export function startSettingsSync(retryMs = [2000, 5000, 10_000, 30_000]): () => void {
  const started = currentDocument();
  let stopped = false;
  let retry: ReturnType<typeof setTimeout> | undefined;
  const attempt = (n: number): Promise<void> =>
    load(started).catch(() => {
      if (!stopped) {
        retry = setTimeout(
          () => {
            queue = queue.then(() => attempt(n + 1));
          },
          retryMs[Math.min(n, retryMs.length - 1)],
        );
      }
    });
  const stops = [
    useSettingsStore.subscribe((now, was) => {
      const hide = now.privacy.hide_amounts;
      if (!applying && hide !== was.privacy.hide_amounts) {
        if (hide) localStorage.setItem(HIDE_UNSAVED, '1');
        else localStorage.removeItem(HIDE_UNSAVED);
      }
      schedule();
    }),
    listen((m) => {
      // Best effort: a read that fails is mended by the next save's merge.
      if (m.kind === 'settings') queue = queue.then(reread).catch(() => undefined);
    }),
    useThemeStore.subscribe(schedule),
    useMyDefaults.subscribe(schedule),
    subscribeTools(schedule),
  ];
  const flush = () => {
    if (timer === null) return;
    clearTimeout(timer);
    timer = null;
    enqueue(true);
  };
  window.addEventListener('pagehide', flush);
  queue = queue.then(() => attempt(0));
  return () => {
    stopped = true;
    clearTimeout(retry);
    for (const stop of stops) stop();
    window.removeEventListener('pagehide', flush);
    if (timer !== null) clearTimeout(timer);
    timer = null;
  };
}

/**
 * Import a settings file (Export's, or a bare document): saved through the same validation as
 * every save (a 422 names the bad value), then put in the stores. In the saves' queue, the change
 * waiting to be saved dropped: the import replaces it.
 */
export function importSettings(file: unknown): Promise<void> {
  if (timer !== null) clearTimeout(timer);
  timer = null;
  const run = queue.then(() => importNow(file));
  queue = run.catch(() => undefined);
  return run;
}

function keepSavedFolder(dir: string | null): void {
  const store = useSettingsStore.getState();
  applying = true;
  try {
    store.set({ storage: { ...store.storage, backup_dir: dir } });
  } finally {
    applying = false;
  }
}

/**
 * Settings › Storage's second backup folder (DEF5, ADR 0129): the backend checks it against the
 * disk, so it is saved at once and alone, on top of the server's document. A refused folder (the
 * 422 says why) never reaches the stores, so it cannot hold up the other settings' saves.
 */
export function saveBackupDir(dir: string | null): Promise<void> {
  const run = queue.then(async () => {
    for (let attempt = 0; attempt < 2; attempt++) {
      // Not loaded yet: read for this save alone, as `synced` is what the stores were given.
      const base =
        revision === null || synced === null
          ? await fetchSettings()
          : { revision, settings: synced };
      const storage = { ...base.settings.storage, backup_dir: dir };
      try {
        const saved = await saveSettings(base.revision, { ...base.settings, storage });
        if (revision !== null) adopt(saved);
        keepSavedFolder(dir);
        post({ kind: 'settings' });
        return;
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 409)) throw error;
        await reread(); // another window's changes, then the folder on top of them
      }
    }
  });
  queue = run.catch(() => undefined);
  return run;
}

/** A file exported before DEF2 keeps its time zone in `chart`: it moves to `dates`; one before
 *  DEF3 has the heatmap on or off: on is "normal"; one before ER3 (`version` under 4) saved the
 *  default accent as blue: the theme's own; one before BT1 (under 5) saved the default rate as 0:
 *  the new default; one before BT5 (under 6) opens Agents on its new Home; one before
 *  WV6 (under 7) keeps notifications a year, not 30 days; one before TX5 has one yearly income:
 *  2026's, and next year's: 2028's; one before DP1 (under 9) has no Portfolio button in its rail.
 *  As the backend's `settings_v1_to_v2` to `settings_v8_to_v9` move a saved document. */
function upgrade(doc: Record<string, unknown>, version: unknown): Record<string, unknown> {
  let out = doc;
  const chart = out['chart'];
  if (typeof chart === 'object' && chart !== null && 'time_zone' in chart) {
    const { time_zone, ...rest } = chart;
    const dates = typeof out['dates'] === 'object' && out['dates'] !== null ? out['dates'] : {};
    out = { ...out, chart: rest, dates: { ...dates, time_zone } };
  }
  const look = out['appearance'];
  if (typeof look === 'object' && look !== null && 'heatmap' in look) {
    const { heatmap } = look;
    if (typeof heatmap === 'boolean') {
      out = { ...out, appearance: { ...look, heatmap: heatmap ? 'normal' : 'off' } };
    }
  }
  const after = out['appearance'];
  if (typeof version === 'number' && version < 4 && isRecord(after) && after['accent'] === 'blue') {
    out = { ...out, appearance: { ...after, accent: 'theme' } };
  }
  const calc = out['calculations'];
  if (typeof version === 'number' && version < 5 && isRecord(calc)) {
    out = { ...out, calculations: withNewRate(calc) };
  }
  const general = out['general'];
  if (typeof version === 'number' && version < 6 && isRecord(general)) {
    const tabs = general['start_tabs'];
    if (isRecord(tabs)) {
      const moved = { ...tabs };
      if (moved['agents'] === 'recommendations' || moved['agents'] === 'stages')
        moved['agents'] = 'home';
      if (moved['research'] === 'agent') moved['research'] = 'returns';
      out = { ...out, general: { ...general, start_tabs: moved } };
    }
  }
  const opens = out['general'];
  if (typeof version === 'number' && version < 9 && isRecord(opens) && isRecord(opens['rail'])) {
    const { rail } = opens;
    if (Array.isArray(rail['pinned'])) {
      const pinned = withPortfolio(rail['pinned'] as RailItem[]);
      out = { ...out, general: { ...opens, rail: { ...rail, pinned } } };
    }
  }
  const inbox = out['notifications'];
  if (typeof version === 'number' && version < 7 && isRecord(inbox) && inbox['inbox_days'] === 30) {
    out = { ...out, notifications: { ...inbox, inbox_days: NOTIFICATION_DEFAULTS.inbox_days } };
  }
  const own = out['portfolio'];
  if (isRecord(own) && ('yearly_income_ils' in own || 'next_income_ils' in own)) {
    const { yearly_income_ils: first, next_income_ils: next, ...rest } = own;
    const incomes = { ...(first ? { 2026: first } : {}), ...(next == null ? {} : { 2028: next }) };
    out = { ...out, portfolio: { ...rest, incomes_ils: incomes } };
  }
  return out;
}

async function importNow(file: unknown): Promise<void> {
  const exported = isRecord(file) && 'settings' in file;
  const doc = upgrade(
    (exported ? file['settings'] : file) as Record<string, unknown>,
    exported ? file['schema_version'] : undefined,
  ) as unknown as AppSettings;
  // Not the file's: an import must not show the amounts (Hide amounts, QW5).
  if (isRecord(doc))
    doc.privacy = {
      ...doc.privacy,
      hide_amounts: useSettingsStore.getState().privacy.hide_amounts,
    };
  const current = revision ?? (await fetchSettings()).revision;
  let saved;
  try {
    saved = await saveSettings(current, doc);
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 409)) throw error;
    saved = await saveSettings((await fetchSettings()).revision, doc);
  }
  adopt(saved);
  post({ kind: 'settings' });
  fromServer(saved.settings);
}

/** Forget the sync's state (tests). */
export function resetSettingsSync(): void {
  revision = null;
  synced = null;
  applying = false;
  if (timer !== null) clearTimeout(timer);
  timer = null;
  queue = Promise.resolve();
  resetLoaded();
}
