import { ApiError } from '../api/client.ts';
import { fetchSettings, saveSettings, type AppSettings } from '../api/settings.ts';
import { sanitizeMyDefaults, useMyDefaults, type MyDefaults } from './myDefaultsStore.ts';
import { sanitizePersisted, useSettingsStore, type SettingsState } from './settingsStore.ts';
import { sanitizePersisted as sanitizeTheme, useThemeStore, type Theme } from './themeStore.ts';

/**
 * The settings' home is one document in `app.db` (DEF0, ADR 0119); the stores keep a local copy
 * (their old localStorage keys), shown at once so nothing flashes. At start the server's document
 * wins; never saved, the local copy is moved in (only when this browser holds one). A change is
 * saved a moment later: re-read on a conflict and merged by field, so two windows that changed
 * different settings both keep theirs (the same field: the last save wins).
 */

export const SAVE_DELAY_MS = 300;
/** The local copies a first start moves into the document. */
const OLD_KEYS = ['chartlab.settings', 'chartlab.theme', 'chartlab.myDefaults'];

type Prefs = Omit<SettingsState, 'set'>;

/** The document of these values (the stores' fields in the API's names). */
export function documentOf(s: Prefs, theme: Theme, mine: MyDefaults): AppSettings {
  return {
    appearance: {
      theme,
      accent: s.accent,
      text_scale: s.textScale,
      backdrop: s.backdrop,
      watermark: s.watermark,
      pulse: s.pulse,
      heatmap: s.heatmap,
      image_dim: s.imageDim,
      image_blur: s.imageBlur,
    },
    chart: {
      time_zone: s.timeZone,
      up_color: s.upColor,
      down_color: s.downColor,
      last_price_line: s.lastPriceLine,
      volume: s.volume,
      quiet_volume: s.quietVolume,
    },
    my_defaults: { risk: mine.risk },
  };
}

/** The app's own defaults: the stores' sanitizers on nothing. */
export const appDefaults = (): AppSettings =>
  documentOf(sanitizePersisted(undefined), sanitizeTheme(undefined).theme, sanitizeMyDefaults({}));

/** The document the stores hold now. */
export const currentDocument = (): AppSettings =>
  documentOf(useSettingsStore.getState(), useThemeStore.getState().theme, useMyDefaults.getState());

/** Put `doc` in the stores, each value checked by its store's sanitizer. */
export function setDocument(doc: AppSettings): void {
  const a = doc.appearance;
  const c = doc.chart;
  useSettingsStore.getState().set(
    sanitizePersisted({
      timeZone: c.time_zone,
      upColor: c.up_color,
      downColor: c.down_color,
      lastPriceLine: c.last_price_line,
      volume: c.volume,
      quietVolume: c.quiet_volume,
      accent: a.accent,
      textScale: a.text_scale,
      backdrop: a.backdrop,
      watermark: a.watermark,
      pulse: a.pulse,
      heatmap: a.heatmap,
      imageDim: a.image_dim,
      imageBlur: a.image_blur,
    }),
  );
  useThemeStore.setState(sanitizeTheme({ theme: a.theme }));
  useMyDefaults.setState(sanitizeMyDefaults(doc.my_defaults));
}

type Flat = Map<string, string>;

/** Every leaf of `doc` by its path ("appearance.theme"), its value as JSON. */
function flatten(doc: unknown, at = '', out: Flat = new Map()): Flat {
  if (typeof doc === 'object' && doc !== null && !Array.isArray(doc)) {
    // A section's object; an entry of my defaults is one leaf (saved and forgotten whole).
    if (at.startsWith('my_defaults.')) out.set(at, JSON.stringify(doc));
    else for (const [k, v] of Object.entries(doc)) flatten(v, at === '' ? k : `${at}.${k}`, out);
  } else out.set(at, JSON.stringify(doc ?? null));
  return out;
}

/** The paths whose value differs between two documents. */
export function changedPaths(before: AppSettings, after: AppSettings): string[] {
  const a = flatten(before);
  const b = flatten(after);
  return [...new Set([...a.keys(), ...b.keys()])].filter((p) => a.get(p) !== b.get(p));
}

/** `base` with the values of `paths` taken from `from`. */
export function overlay(base: AppSettings, from: AppSettings, paths: string[]): AppSettings {
  const out = structuredClone(base) as Record<string, unknown>;
  const source = flatten(from);
  for (const path of paths) {
    const keys = path.split('.');
    const last = keys.pop();
    if (last === undefined) continue;
    let node = out;
    for (const key of keys) {
      const next = node[key];
      node[key] = typeof next === 'object' && next !== null ? next : {};
      node = node[key] as Record<string, unknown>;
    }
    const value = source.get(path);
    node[last] = value === undefined ? null : (JSON.parse(value) as unknown);
  }
  return out as AppSettings;
}

let revision: number | null = null;
let synced: AppSettings | null = null;
/** True while the server's document is put in the stores: that is not a change to save. */
let applying = false;
let timer: ReturnType<typeof setTimeout> | null = null;
let queue: Promise<void> = Promise.resolve();

function fromServer(doc: AppSettings): void {
  applying = true;
  try {
    setDocument(doc);
  } finally {
    applying = false;
  }
}

/** Save the fields changed since the last sync, merged on a conflict (three tries). */
async function save(keepalive = false): Promise<void> {
  for (let attempt = 0; attempt < 3; attempt++) {
    if (revision === null || synced === null) return; // not loaded (offline): the local copy
    const local = currentDocument();
    const paths = changedPaths(synced, local);
    if (paths.length === 0) return;
    try {
      const saved = await saveSettings(revision, overlay(synced, local, paths), keepalive);
      revision = saved.revision;
      synced = saved.settings;
      return;
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 409)) return; // kept locally
      const latest = await fetchSettings();
      revision = latest.revision;
      synced = latest.settings;
      fromServer(overlay(latest.settings, local, paths));
    }
  }
}

function enqueue(keepalive = false): void {
  queue = queue.then(() => save(keepalive)).catch(() => undefined);
}

function schedule(): void {
  if (applying) return;
  if (timer !== null) clearTimeout(timer);
  timer = setTimeout(() => {
    timer = null;
    enqueue();
  }, SAVE_DELAY_MS);
}

async function load(): Promise<void> {
  try {
    const got = await fetchSettings();
    revision = got.revision;
    synced = got.settings;
    if (got.revision > 0) fromServer(got.settings);
    else if (OLD_KEYS.some((key) => localStorage.getItem(key) !== null)) enqueue();
  } catch {
    // No backend: the app runs on the local copy.
  }
}

/** Load the document, then save every change; returns the stop function (App's effect). */
export function startSettingsSync(): () => void {
  const stops = [
    useSettingsStore.subscribe(schedule),
    useThemeStore.subscribe(schedule),
    useMyDefaults.subscribe(schedule),
  ];
  const flush = () => {
    if (timer === null) return;
    clearTimeout(timer);
    timer = null;
    enqueue(true);
  };
  window.addEventListener('pagehide', flush);
  queue = queue.then(load);
  return () => {
    for (const stop of stops) stop();
    window.removeEventListener('pagehide', flush);
    if (timer !== null) clearTimeout(timer);
    timer = null;
  };
}

/**
 * Import a settings file (Export's, or a bare document): saved through the same validation as
 * every save (a 422 names the bad value), then put in the stores.
 */
export async function importSettings(file: unknown): Promise<void> {
  const doc = (
    typeof file === 'object' && file !== null && 'settings' in file ? file.settings : file
  ) as AppSettings;
  const current = revision ?? (await fetchSettings()).revision;
  let saved;
  try {
    saved = await saveSettings(current, doc);
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 409)) throw error;
    saved = await saveSettings((await fetchSettings()).revision, doc);
  }
  revision = saved.revision;
  synced = saved.settings;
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
}
