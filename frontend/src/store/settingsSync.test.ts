import { waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { AppSettings } from '../api/settings.ts';
import { CURRENCY_DEFAULTS } from '../components/formatNumber.ts';
import { MARKET_DATA_DEFAULTS, STORAGE_DEFAULTS } from './dataSettings.ts';
import { jsonResponse, stubApi } from '../test/render.tsx';
import { useDrawingStore } from './drawingStore.ts';
import { useIndicatorPicks } from './indicatorPicksStore.ts';
import { useLaneLooks } from './laneLooks.ts';
import { useMyDefaults } from './myDefaultsStore.ts';
import { PRIVACY_DEFAULTS } from './privacySettings.ts';
import {
  appDefaults,
  changedPaths,
  currentDocument,
  importSettings,
  overlay,
  resetSettingsSync,
  saveBackupDir,
  savedNow,
  startSettingsSync,
  setDocument,
  whenSettingsLoaded,
} from './settingsSync.ts';
import { useSettingsStore } from './settingsStore.ts';
import { useThemeStore } from './themeStore.ts';
import { subscribeTools } from './toolsSettings.ts';

interface Server {
  revision: number;
  settings: AppSettings;
  puts: { revision: number; settings: AppSettings }[];
}

/** A settings backend of one document, with revisions as `/api/settings` has them. */
function backend(revision: number, settings: AppSettings = appDefaults()): Server {
  const server: Server = { revision, settings, puts: [] };
  stubApi({
    '/api/settings': (_url, init) => {
      if (init?.method === 'PUT') {
        const body = JSON.parse(init.body as string) as Server['puts'][number];
        server.puts.push(body);
        if (body.revision !== server.revision) {
          return jsonResponse({ title: 'Conflict', status: 409, code: 'revision_conflict' }, 409);
        }
        if (body.settings.storage.backup_dir === 'Z:\\unplugged') {
          return jsonResponse(
            {
              detail: 'The folder Z:\\unplugged does not exist.',
              status: 422,
              code: 'backup_folder',
            },
            422,
          );
        }
        if (body.settings.my_defaults.indicators?.['bogus'] !== undefined) {
          return jsonResponse(
            { detail: 'Unknown indicator: bogus', status: 422, code: 'invalid_params' },
            422,
          );
        }
        if (body.settings.appearance.theme === ('neon' as never)) {
          return jsonResponse({ detail: 'theme: neon', status: 422, code: 'invalid' }, 422);
        }
        server.revision += 1;
        // As the backend's model: a missing section (an old file's) takes its defaults.
        server.settings = { ...appDefaults(), ...body.settings };
      }
      return jsonResponse({ revision: server.revision, settings: server.settings });
    },
  });
  return server;
}

function withTheme(theme: 'light' | 'paper' | 'midnight'): AppSettings {
  const doc = appDefaults();
  return { ...doc, appearance: { ...doc.appearance, theme } };
}

let stop: () => void = () => undefined;

beforeEach(() => {
  localStorage.clear();
  resetSettingsSync();
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useThemeStore.setState(useThemeStore.getInitialState());
  useMyDefaults.setState(useMyDefaults.getInitialState());
  // The tests run shuffled: a test's lanes must not reach the next one.
  useLaneLooks.setState(useLaneLooks.getInitialState());
  useIndicatorPicks.setState({
    favourites: [],
    recent: [],
    recentSymbols: [],
    recentSymbolsKept: 10,
  });
  useDrawingStore.setState({
    magnet: 'off',
    stayInDrawing: false,
    lastTool: {},
    lastStyle: {},
    iconName: 'arrow-up',
  });
});

afterEach(() => {
  stop();
  localStorage.removeItem('chartlab.phone');
});

describe('settings sync (DEF0)', () => {
  it('finds the changed fields, and an entry of my defaults as one', () => {
    const before = appDefaults();
    const after = currentDocument();
    expect(changedPaths(before, after)).toEqual([]);
    useThemeStore.getState().setTheme('paper');
    useMyDefaults.getState().save('risk', { position: 5000, side: 'short', level: 0.95 });
    expect(changedPaths(before, currentDocument())).toEqual([
      'appearance.theme',
      'my_defaults.risk',
    ]);
  });

  it('My colors go to the server and come back (QW1)', async () => {
    const before = appDefaults();
    useSettingsStore.setState({ pnl: 'my_colors', gainColor: '#3366ff' });
    const mine = currentDocument();
    expect(changedPaths(before, mine)).toEqual(['appearance.pnl', 'appearance.gain_color']);
    useSettingsStore.setState({ pnl: 'green_red', gainColor: null });
    backend(4, mine);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useSettingsStore.getState()).toMatchObject({
        pnl: 'my_colors',
        gainColor: '#3366ff',
        lossColor: null,
      });
    });
    useSettingsStore.setState({ pnl: 'green_red', gainColor: null });
  });

  it('keeps a field the server has and this frontend does not hold yet', () => {
    const server = appDefaults() as AppSettings & { future?: { knob: number } };
    server.future = { knob: 3 };
    const local = withTheme('paper');
    expect(changedPaths(server, local)).toEqual(['appearance.theme']);
    const saved = overlay(server, local, changedPaths(server, local)) as typeof server;
    expect(saved.future).toEqual({ knob: 3 });
  });

  it('merges by field: the other window keeps its own change', () => {
    const mine = withTheme('paper');
    const theirs = appDefaults();
    theirs.chart = { ...theirs.chart, volume: false };
    const merged = overlay(theirs, mine, ['appearance.theme']);
    expect(merged.appearance.theme).toBe('paper');
    expect(merged.chart.volume).toBe(false);
  });

  it('opens on the server’s document when it was saved', async () => {
    backend(4, withTheme('midnight'));
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useThemeStore.getState().theme).toBe('midnight');
    });
  });

  it('moves this browser’s old settings in when nothing was saved yet', async () => {
    useThemeStore.getState().setTheme('light'); // written to chartlab.theme
    const server = backend(0);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(server.revision).toBe(1);
    });
    expect(server.settings.appearance.theme).toBe('light');
  });

  it('a clean browser and nothing saved: nothing is sent', async () => {
    const server = backend(0);
    stop = startSettingsSync();
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect(server.puts).toEqual([]);
  });

  it('another window’s save comes here at once, under what is not saved here yet (DH9)', async () => {
    const said: unknown[] = [];
    let hear: (message: unknown) => void = () => undefined;
    vi.stubGlobal(
      'BroadcastChannel',
      class {
        set onmessage(on: (event: { data: unknown }) => void) {
          hear = (data) => {
            on({ data });
          };
        }
        postMessage = (message: unknown) => said.push(message);
        close = () => undefined;
      },
    );
    const server = backend(1);
    stop = startSettingsSync();
    await whenSettingsLoaded();
    server.revision = 2;
    server.settings = { ...withTheme('midnight'), storage: { ...STORAGE_DEFAULTS } };
    hear({ kind: 'settings' });
    await waitFor(() => {
      expect(useThemeStore.getState().theme).toBe('midnight');
    });
    // It is no change of this window's: nothing is saved, and nothing is said back.
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect([server.puts, said]).toEqual([[], []]);
    // A change here that waits for its save stays.
    useSettingsStore.setState({ pnl: 'my_colors' });
    server.revision = 3;
    server.settings = withTheme('paper');
    hear({ kind: 'settings' });
    await waitFor(() => {
      expect(server.revision).toBe(4);
    });
    expect(server.settings.appearance).toMatchObject({ theme: 'paper', pnl: 'my_colors' });
    expect(useThemeStore.getState().theme).toBe('paper');
    await waitFor(() => {
      expect(said).toEqual([{ kind: 'settings' }]);
    });
    await saveBackupDir('D:\\Backups');
    expect(said).toHaveLength(2);
    useSettingsStore.setState({ pnl: 'green_red' });
    vi.unstubAllGlobals();
  });

  it('saves a change, merged with what another window saved meanwhile', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(server.puts.length).toBe(0);
    });
    await new Promise((resolve) => setTimeout(resolve, 50));
    // Another window turned the volume off.
    server.revision = 2;
    server.settings = {
      ...appDefaults(),
      chart: { ...appDefaults().chart, volume: false },
    };
    useThemeStore.getState().setTheme('paper');
    await waitFor(() => {
      expect(server.revision).toBe(3);
    });
    expect(server.settings.appearance.theme).toBe('paper');
    expect(server.settings.chart.volume).toBe(false);
    expect(useSettingsStore.getState().volume).toBe(false);
  });

  it('savedNow sends the change waiting to be saved at once (DEF11 Copy diagnostics)', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await new Promise((resolve) => setTimeout(resolve, 50));
    useThemeStore.getState().setTheme('paper');
    expect(server.puts).toHaveLength(0); // still waiting SAVE_DELAY_MS
    await savedNow();
    expect(server.settings.appearance.theme).toBe('paper');
  });

  it('on the phone nothing is saved, and the amounts are hidden or shown there by it alone', async () => {
    localStorage.setItem('chartlab.phone', '1');
    const server = backend(1);
    useThemeStore.getState().setTheme('paper');
    for (const [here, there] of [
      [true, false],
      [true, true],
      [false, true],
      [false, false],
    ] as const) {
      const { privacy, set } = useSettingsStore.getState();
      set({ privacy: { ...privacy, hide_amounts: here } });
      server.settings = {
        ...appDefaults(),
        privacy: { ...appDefaults().privacy, hide_amounts: there },
      };
      stop = startSettingsSync();
      await savedNow();
      expect(useSettingsStore.getState().privacy.hide_amounts).toBe(here);
      stop();
    }
    expect(server.puts).toHaveLength(0);
  });

  it('retries an unreachable backend, and a change made meanwhile wins and is saved', async () => {
    const server = backend(2, withTheme('midnight'));
    let down = true;
    const real = globalThis.fetch;
    vi.stubGlobal('fetch', (url: string, init?: RequestInit) =>
      down ? Promise.reject(new TypeError('Failed to fetch')) : real(url, init),
    );
    stop = startSettingsSync([20]);
    await new Promise((resolve) => setTimeout(resolve, 30));
    useSettingsStore.getState().set({ volume: false }); // changed while the backend is down
    down = false;
    await waitFor(() => {
      expect(server.revision).toBe(3);
    });
    expect(server.settings.chart.volume).toBe(false);
    expect(server.settings.appearance.theme).toBe('midnight'); // the rest: the server's
    expect(useThemeStore.getState().theme).toBe('midnight');
  });

  it('a save that failed is tried again', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await new Promise((resolve) => setTimeout(resolve, 50));
    const real = globalThis.fetch;
    let fail = 1;
    vi.stubGlobal('fetch', (url: string, init?: RequestInit) =>
      init?.method === 'PUT' && fail-- > 0
        ? Promise.resolve(new Response('', { status: 503 }))
        : real(url, init),
    );
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      useThemeStore.getState().setTheme('paper');
      await vi.advanceTimersByTimeAsync(400);
      expect(server.revision).toBe(1);
      await vi.advanceTimersByTimeAsync(5000);
      await vi.waitFor(() => {
        expect(server.revision).toBe(2);
      });
    } finally {
      vi.useRealTimers();
    }
    expect(server.settings.appearance.theme).toBe('paper');
  });

  it('imports a file through the same validation', async () => {
    const server = backend(1);
    await importSettings({ app: 'ChartLab settings', settings: withTheme('midnight') });
    expect(server.revision).toBe(2);
    expect(useThemeStore.getState().theme).toBe('midnight');
    await expect(importSettings({ settings: withTheme('neon' as never) })).rejects.toThrow(
      'theme: neon',
    );
    expect(useThemeStore.getState().theme).toBe('midnight');
  });

  it('an import keeps the amounts hidden (QW5)', async () => {
    const server = backend(1);
    useSettingsStore.getState().set({ privacy: { ...PRIVACY_DEFAULTS, hide_amounts: true } });
    await importSettings({ app: 'ChartLab settings', settings: withTheme('midnight') });
    expect(server.settings.privacy.hide_amounts).toBe(true);
    expect(useSettingsStore.getState().privacy.hide_amounts).toBe(true);
    // A file from before the section was, or a part of one, says nothing of it (QW7).
    const old: Partial<AppSettings> = withTheme('light');
    delete old.privacy;
    await importSettings({ app: 'ChartLab settings', settings: old });
    expect(useThemeStore.getState().theme).toBe('light');
    expect(server.settings.privacy.hide_amounts).toBe(true);
    expect(useSettingsStore.getState().privacy.hide_amounts).toBe(true);
  });

  const hidden = () => useSettingsStore.getState().privacy.hide_amounts;
  const hide = (hide_amounts: boolean) => {
    useSettingsStore.getState().set({ privacy: { ...PRIVACY_DEFAULTS, hide_amounts } });
  };

  it('Hide amounts turned on while an older save is on its way holds over a reload (QW7)', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await whenSettingsLoaded();
    const old = structuredClone(server.settings);
    let answer: (saved: Promise<Response>) => void = () => undefined;
    const put = new Promise<Response>((resolve) => {
      answer = resolve;
    });
    vi.stubGlobal(
      'fetch',
      vi.fn(() => put),
    );
    useThemeStore.getState().setTheme('light');
    const saving = savedNow();
    hide(true);
    await waitFor(() => {
      expect(fetch).toHaveBeenCalled();
    });
    answer(jsonResponse({ revision: 2, settings: old }));
    await saving;
    stop();
    resetSettingsSync();
    const back = backend(2, old);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(back.settings.privacy.hide_amounts).toBe(true);
    });
    expect(hidden()).toBe(true);
  });

  it('Hide amounts pressed twice is no change: another browser’s choice wins (QW7)', async () => {
    for (const saved of [false, true]) {
      const privacy = { ...PRIVACY_DEFAULTS, hide_amounts: saved };
      const server = backend(1, { ...appDefaults(), privacy });
      stop = startSettingsSync();
      await whenSettingsLoaded();
      hide(!saved);
      hide(saved);
      await savedNow();
      stop();
      resetSettingsSync();
      server.settings = { ...server.settings, privacy: { ...privacy, hide_amounts: !saved } };
      stop = startSettingsSync();
      await waitFor(() => {
        expect(hidden()).toBe(!saved);
      });
      stop();
      resetSettingsSync();
    }
  });

  it('Hide amounts switched while the server is silent holds over a reload (QW7)', async () => {
    stubApi({ '/api/settings': () => jsonResponse({ status: 503 }, 503) });
    stop = startSettingsSync([60_000]);
    hide(true);
    // The page again, from this browser's copy, with the server back and its older document.
    stop();
    resetSettingsSync();
    const server = backend(1);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(server.settings.privacy.hide_amounts).toBe(true);
    });
    expect(hidden()).toBe(true);
    await savedNow();

    // Saved, it is no change any more: what another browser turned off is off here too.
    stop();
    resetSettingsSync();
    server.settings = { ...server.settings, privacy: PRIVACY_DEFAULTS };
    stop = startSettingsSync();
    await waitFor(() => {
      expect(hidden()).toBe(false);
    });
  });

  it('maps Dates & time and Currency both ways, the time zone into dates (DEF2)', async () => {
    const doc = appDefaults();
    const saved: AppSettings = {
      ...doc,
      dates: { ...doc.dates, format: 'iso', week_start: 'monday', time_zone: 'UTC' },
      currency: { ...CURRENCY_DEFAULTS, shekel: 'NIS', dollar: 'USD', place: 'after' },
    };
    backend(1, saved);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useSettingsStore.getState().timeZone).toBe('UTC');
    });
    const s = useSettingsStore.getState();
    expect(s.dates.format).toBe('iso');
    expect(s.dates.weekStart).toBe('monday');
    // A currency saved before DEF5 has no euro, pound or home currency: theirs are the defaults.
    expect(s.currency).toEqual({
      ...CURRENCY_DEFAULTS,
      shekel: 'NIS',
      dollar: 'USD',
      place: 'after',
    });
    expect(currentDocument().dates).toEqual(saved.dates);
  });

  it('maps Market data and Storage both ways; a document before DEF5 reads the defaults', async () => {
    const doc = appDefaults();
    expect(doc.market_data).toEqual(MARKET_DATA_DEFAULTS);
    expect(doc.storage).toEqual(STORAGE_DEFAULTS);
    const saved: AppSettings = {
      ...doc,
      market_data: { ...MARKET_DATA_DEFAULTS, providers: ['alpaca', 'yahoo'], quotes_s: 5 },
      storage: { ...STORAGE_DEFAULTS, keep_daily: 14, memory_gb: 4 },
    };
    backend(1, saved);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useSettingsStore.getState().marketData.quotes_s).toBe(5);
    });
    expect(useSettingsStore.getState().marketData.providers).toEqual(['alpaca', 'yahoo']);
    expect(useSettingsStore.getState().storage.memory_gb).toBe(4);
    expect(currentDocument().market_data).toEqual(saved.market_data);
    expect(currentDocument().storage).toEqual(saved.storage);
  });

  it('saves the second backup folder alone; a refused one never reaches the store', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await new Promise((resolve) => setTimeout(resolve, 50));
    await expect(saveBackupDir('Z:\\unplugged')).rejects.toThrow('does not exist');
    expect(useSettingsStore.getState().storage.backup_dir).toBeNull();
    await saveBackupDir('E:\\backups');
    expect(useSettingsStore.getState().storage.backup_dir).toBe('E:\\backups');
    expect(server.settings.storage.backup_dir).toBe('E:\\backups');
    // The other settings still save.
    useThemeStore.getState().setTheme('paper');
    await waitFor(() => {
      expect(server.settings.appearance.theme).toBe('paper');
    });
    expect(server.settings.storage.backup_dir).toBe('E:\\backups');
  });

  it('a folder saved over another browser’s changes keeps them, in the saves after it too (TX5)', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await whenSettingsLoaded();
    // Another browser, which tells this one nothing: an income, and the volume off.
    const doc = appDefaults();
    server.settings = {
      ...doc,
      chart: { ...doc.chart, volume: false },
      portfolio: { ...doc.portfolio, incomes_ils: { 2024: 1 } },
    };
    server.revision = 2;
    await saveBackupDir('E:\\backups');
    useThemeStore.getState().setTheme('paper');
    await waitFor(() => {
      expect(server.settings.appearance.theme).toBe('paper');
    });
    expect(server.settings.storage.backup_dir).toBe('E:\\backups');
    expect(server.settings.chart.volume).toBe(false);
    expect(server.settings.portfolio.incomes_ils).toEqual({ 2024: 1 });
  });

  it('a refused folder in an ordinary save goes back to the saved one; the rest saves', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await new Promise((resolve) => setTimeout(resolve, 50));
    const store = useSettingsStore.getState();
    store.set({ storage: { ...store.storage, backup_dir: 'Z:\\unplugged' } });
    useThemeStore.getState().setTheme('paper');
    await waitFor(() => {
      expect(server.settings.appearance.theme).toBe('paper');
    });
    expect(useSettingsStore.getState().storage.backup_dir).toBeNull();
    expect(server.settings.storage.backup_dir).toBeNull();
  });

  it('imports a file saved before DEF2, its time zone moved from chart to dates', async () => {
    const server = backend(1);
    const old = appDefaults() as unknown as Record<string, Record<string, unknown>>;
    const rest = { ...old };
    delete rest['dates'];
    await importSettings({
      app: 'ChartLab settings',
      schema_version: 1,
      settings: { ...rest, chart: { ...old['chart'], time_zone: 'America/New_York' } },
    });
    expect(server.settings.chart).not.toHaveProperty('time_zone');
    expect(server.settings.dates.time_zone).toBe('America/New_York');
    expect(useSettingsStore.getState().timeZone).toBe('America/New_York');
  });

  it('maps General and the DEF3 look both ways; an old file’s on/off heatmap is read (DEF3)', async () => {
    const doc = appDefaults();
    const saved: AppSettings = {
      ...doc,
      general: {
        ...doc.general,
        start_view: 'markets',
        start_tabs: { research: 'returns', planner: 'last', agents: 'recommendations' },
        toast_seconds: null,
        notify: { alerts: true, accounts: true, board: true, runs: true },
        quick_look: false,
        strip: { show: false, symbols: ['MSFT'] },
      },
      appearance: { ...doc.appearance, pnl: 'reverse', number_font: 'mono', chart_text: 14 },
    };
    const server = backend(1, saved);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useSettingsStore.getState().pnl).toBe('reverse');
    });
    const s = useSettingsStore.getState();
    expect(s.general).toMatchObject({ startView: 'markets', toastSeconds: null });
    expect(s.general.startTabs.planner).toBe('last');
    expect(s.general.notify.runs).toBe(true);
    expect(s).toMatchObject({ numberFont: 'mono', chartText: 14 });
    expect(currentDocument().general).toEqual(saved.general);
    expect(currentDocument().appearance).toEqual(saved.appearance);

    const old = appDefaults() as unknown as Record<string, Record<string, unknown>>;
    const rest = { ...old };
    delete rest['general'];
    await importSettings({
      app: 'ChartLab settings',
      schema_version: 2,
      settings: { ...rest, appearance: { ...old['appearance'], heatmap: false } },
    });
    expect(server.settings.appearance.heatmap).toBe('off');
    expect(useSettingsStore.getState().heatmap).toBe('off');
  });
  it('maps Follow Windows both ways; an old file’s blue accent is the theme’s own (ER3)', async () => {
    const doc = appDefaults();
    const saved: AppSettings = {
      ...doc,
      appearance: {
        ...doc.appearance,
        theme: 'black',
        follow_system: true,
        day_theme: 'paper',
        night_theme: 'contrast',
      },
    };
    const server = backend(1, saved);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useThemeStore.getState().follow).toBe(true);
    });
    expect(useThemeStore.getState()).toMatchObject({
      theme: 'black',
      day: 'paper',
      night: 'contrast',
    });
    expect(currentDocument().appearance).toEqual(saved.appearance);

    const old = appDefaults() as unknown as Record<string, Record<string, unknown>>;
    for (const [version, read] of [
      [3, 'theme'],
      [4, 'blue'],
    ] as const) {
      await importSettings({
        app: 'ChartLab settings',
        schema_version: version,
        settings: { ...old, appearance: { ...old['appearance'], accent: 'blue' } },
      });
      expect(server.settings.appearance.accent).toBe(read);
    }
  });
  it('imports a file from before BT1 with its rate of 0 as the new default (BT1)', async () => {
    const server = backend(0);
    stop = startSettingsSync();
    const old = appDefaults();
    for (const [version, saved, read] of [
      [4, 0, 2],
      [4, 3.5, 3.5],
      [5, 0, 0],
    ] as const) {
      await importSettings({
        app: 'ChartLab settings',
        schema_version: version,
        settings: { ...old, calculations: { ...old.calculations, risk_free_pct: saved } },
      });
      expect(server.settings.calculations.risk_free_pct).toBe(read);
    }
  });

  it('imports a file from before BT5 with the start tabs that moved (BT5)', async () => {
    const server = backend(0);
    stop = startSettingsSync();
    const old = appDefaults();
    for (const [version, saved, read] of [
      [5, { research: 'agent', agents: 'stages' }, { research: 'returns', agents: 'home' }],
      [5, { research: 'map', agents: 'recommendations' }, { research: 'map', agents: 'home' }],
      [5, { research: 'last', agents: 'paper' }, { research: 'last', agents: 'paper' }],
      [6, { research: 'map', agents: 'ranking' }, { research: 'map', agents: 'ranking' }],
    ] as const) {
      const start_tabs = { ...old.general.start_tabs, ...saved };
      await importSettings({
        app: 'ChartLab settings',
        schema_version: version,
        settings: { ...old, general: { ...old.general, start_tabs } },
      });
      expect(server.settings.general.start_tabs).toMatchObject(read);
    }
  });

  it('keeps notifications a year for a file from before WV6 with the old 30 days', async () => {
    const server = backend(0);
    stop = startSettingsSync();
    const old = appDefaults();
    for (const [version, saved, read] of [
      [6, 30, 365],
      [6, 90, 90],
      [7, 30, 30],
    ] as const) {
      await importSettings({
        app: 'ChartLab settings',
        schema_version: version,
        settings: { ...old, notifications: { ...old.notifications, inbox_days: saved } },
      });
      expect(server.settings.notifications.inbox_days).toBe(read);
    }
  });

  it('pins Portfolio to the rail of a file from before DP1, after Today or last', async () => {
    const server = backend(0);
    stop = startSettingsSync();
    const old = appDefaults();
    for (const [version, saved, read] of [
      [8, ['news', 'today', 'calendar'], ['news', 'today', 'portfolio', 'calendar']],
      [8, ['news'], ['news', 'portfolio']],
      [8, ['portfolio', 'today'], ['portfolio', 'today']],
      [9, ['news'], ['news']],
    ] as const) {
      await importSettings({
        app: 'ChartLab settings',
        schema_version: version,
        settings: {
          ...old,
          general: { ...old.general, rail: { ...old.general.rail, pinned: saved } },
        },
      });
      expect(server.settings.general.rail?.pinned).toEqual(read);
    }
  });

  it('makes the one yearly income of a file from before TX5 2026’s, and next year’s 2028’s', async () => {
    const server = backend(0);
    stop = startSettingsSync();
    const old = appDefaults();
    const rest: Partial<typeof old.portfolio> = { ...old.portfolio };
    delete rest.incomes_ils;
    for (const [saved, read] of [
      [
        { yearly_income_ils: 700_000, next_income_ils: 0 },
        { 2026: 700_000, 2028: 0 },
      ],
      [{ yearly_income_ils: 0, next_income_ils: null }, {}],
      [{ yearly_income_ils: 700_000 }, { 2026: 700_000 }],
      [{ incomes_ils: { 2025: 1 } }, { 2025: 1 }],
    ] as const) {
      await importSettings({
        app: 'ChartLab settings',
        schema_version: 7,
        settings: { ...old, portfolio: { ...rest, ...saved } },
      });
      expect(server.settings.portfolio.incomes_ils).toEqual(read);
      expect(server.settings.portfolio).not.toHaveProperty('yearly_income_ils');
    }
  });

  it('moves the favourites and tool options this browser kept before DEF10 in once', async () => {
    // As the old code wrote them (zustand persist: the state under "state").
    localStorage.setItem(
      'chartlab.indicatorPicks',
      JSON.stringify({ state: { favourites: ['rsi', 'macd'], recent: ['ema'] }, version: 0 }),
    );
    localStorage.setItem(
      'chartlab.drawingTools',
      JSON.stringify({
        state: {
          magnet: 'strong',
          stayInDrawing: true,
          lastTool: { lines: 'ray', gone: 'pencil' },
          iconName: 'flag',
        },
        version: 0,
      }),
    );
    const server = backend(3); // a document saved before DEF10: the tools at the app's
    stop = startSettingsSync();
    await waitFor(() => {
      expect(server.revision).toBe(4);
    });
    expect(server.settings.tools).toEqual({
      favourites: ['rsi', 'macd'],
      recent: ['ema'],
      recent_symbols: [],
      recent_symbols_kept: 10,
      magnet: 'strong',
      stay_in_drawing: true,
      last_tool: { lines: 'ray' },
      icon: 'flag',
      last_style: {},
      lanes: {},
    });
    expect(localStorage.getItem('chartlab.indicatorPicks')).toBeNull();
    expect(localStorage.getItem('chartlab.drawingTools')).toBeNull();
    expect(useDrawingStore.getState().magnet).toBe('strong');

    // Read once: another start keeps the server's (a change there is not overwritten).
    stop();
    resetSettingsSync();
    server.settings = { ...server.settings, tools: { ...server.settings.tools, magnet: 'weak' } };
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useDrawingStore.getState().magnet).toBe('weak');
    });
    expect(useIndicatorPicks.getState().favourites).toEqual(['rsi', 'macd']);
  });

  it('a v3 document from before DEF10 reads with today’s values (DEF10)', async () => {
    const before = appDefaults() as unknown as Record<string, unknown>;
    const old = { ...before };
    delete old['tools'];
    const mine = (before['my_defaults'] ?? {}) as Record<string, unknown>;
    old['my_defaults'] = { ...mine, indicators: undefined, drawings: undefined };
    useIndicatorPicks.setState({ favourites: ['rsi'], recent: [] });
    backend(2, old as unknown as AppSettings);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useIndicatorPicks.getState().favourites).toEqual([]);
    });
    expect(useMyDefaults.getState().indicators).toEqual({});
    expect(useMyDefaults.getState().drawings).toEqual({});
    expect(currentDocument().tools).toEqual(appDefaults().tools);
  });

  it('a v3 document from before DEF11 reads with .env’s log level, and a level round-trips', async () => {
    const old = { ...(appDefaults() as unknown as Record<string, unknown>) };
    delete old['privacy'];
    useSettingsStore.setState({ privacy: { ...PRIVACY_DEFAULTS, log_level: 'ERROR' } });
    const server = backend(2, old as unknown as AppSettings);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useSettingsStore.getState().privacy.log_level).toBeNull();
    });
    useSettingsStore.getState().set({ privacy: { ...PRIVACY_DEFAULTS, log_level: 'DEBUG' } });
    await waitFor(() => {
      expect(server.settings.privacy).toEqual({ ...PRIVACY_DEFAULTS, log_level: 'DEBUG' });
    });
  });

  it('my indicators and drawing tools go to the document and back (DEF10)', async () => {
    const doc = appDefaults();
    const saved: AppSettings = {
      ...doc,
      my_defaults: {
        ...doc.my_defaults,
        indicators: {
          rsi: {
            params: { length: 9 },
            styles: {
              rsi: { color: '#ff0000', line_width: 2, line_style: 'dashed', visible: true },
            },
          },
          macd: {
            params: {},
            styles: { hist: { color: '#00ff00', line_width: 1, line_style: null, visible: false } },
          },
        },
        // As the server returns them: null where unset.
        drawings: {
          rectangle: {
            line_color: '#123456',
            line_width: 3,
            line_style: 'dotted',
            fill: false,
            font_size: null,
          },
        },
      },
    };
    backend(1, saved);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useMyDefaults.getState().indicators['rsi']?.params).toEqual({ length: 9 });
    });
    expect(useMyDefaults.getState().indicators['rsi']?.styles['rsi']).toEqual({
      color: '#ff0000',
      lineWidth: 2,
      lineStyle: 'dashed',
    });
    expect(useMyDefaults.getState().indicators['macd']?.styles['hist']?.visible).toBe(false);
    expect(useMyDefaults.getState().drawings.rectangle?.fill).toBe(false);
    const back = currentDocument().my_defaults;
    expect(back.indicators?.['rsi']?.styles?.['rsi']).toEqual({
      color: '#ff0000',
      line_width: 2,
      line_style: 'dashed',
      visible: true,
    });
    expect(back.indicators?.['macd']?.styles?.['hist']).toEqual({
      color: '#00ff00',
      line_width: 1,
      line_style: null,
      visible: false,
    });
    expect(back.drawings).toEqual(saved.my_defaults.drawings);
    // The server's form is the local one: an unchanged entry is not a change (a 409's merge
    // would otherwise put this window's stale entries over another window's).
    expect(changedPaths(saved, currentDocument())).toEqual([]);
  });

  it('an indicator default the backend refuses is put back; the rest still saves (DEF10)', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useThemeStore.getState().theme).toBe('dark');
    });
    useMyDefaults.getState().saveIndicator('bogus', { params: { length: 3 }, styles: {} });
    useThemeStore.getState().setTheme('paper');
    await waitFor(() => {
      expect(server.settings.appearance.theme).toBe('paper');
    });
    expect(useMyDefaults.getState().indicators['bogus']).toBeUndefined();
    expect(server.settings.my_defaults.indicators).toEqual({});
  });

  it('a look set by hand on a tool is a change to save (SA1)', () => {
    const listener = vi.fn();
    const off = subscribeTools(listener);
    useDrawingStore.setState({
      lastStyle: {
        trend_line: { line_color: '#ff0000', line_width: 2, line_style: 'solid' },
      },
    });
    off();
    expect(listener).toHaveBeenCalledOnce();
  });

  it('an income taken off is taken off app.db too, and another window’s year stays (TX5)', async () => {
    const doc = appDefaults();
    const incomes = (of: Record<string, number>) => ({
      ...doc,
      portfolio: { ...doc.portfolio, incomes_ils: of },
    });
    const server = backend(1, incomes({ 2026: 700_000 }));
    stop = startSettingsSync();
    const type = (incomes_ils: Record<string, number>) => {
      const { portfolio, set } = useSettingsStore.getState();
      set({ portfolio: { ...portfolio, incomes_ils } });
    };
    await waitFor(() => {
      expect(useSettingsStore.getState().portfolio.incomes_ils).toEqual({ 2026: 700_000 });
    });
    type({ 2026: 700_000, 2028: 0 });
    await waitFor(() => {
      expect(server.settings.portfolio.incomes_ils).toEqual({ 2026: 700_000, 2028: 0 });
    });
    // Another window types 2024 meanwhile: the save meets a conflict and keeps it.
    server.settings = incomes({ 2024: 1, 2026: 700_000, 2028: 0 });
    server.revision += 1;
    type({ 2026: 700_000 });
    await waitFor(() => {
      expect(server.settings.portfolio.incomes_ils).toEqual({ 2024: 1, 2026: 700_000 });
    });
    expect(useSettingsStore.getState().portfolio.incomes_ils).toEqual({ 2024: 1, 2026: 700_000 });
    type({});
    await waitFor(() => {
      expect(server.settings.portfolio.incomes_ils).toEqual({});
    });
  });

  it('the lanes’ looks are saved by rule: a text with dots, and one taken off (LK9b)', async () => {
    const server = backend(1);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useThemeStore.getState().theme).toBe('dark');
    });
    const { setLook } = useLaneLooks.getState();
    const look = { names: { '2': 'Dip', '3': 'B' }, colors: {}, buses: {} };
    const text = 'expression:close > 1.5';
    setLook(text, look);
    await waitFor(() => {
      expect(server.settings.tools.lanes).toEqual({ [text]: look });
    });
    setLook(text, { ...look, names: { '3': 'B' } });
    await waitFor(() => {
      expect(server.settings.tools.lanes?.[text]?.names).toEqual({ '3': 'B' });
    });
    setLook(text, { ...look, names: {} });
    await waitFor(() => {
      expect(server.settings.tools.lanes).toEqual({});
    });
    // From the document, and no change of this window's.
    const saved = { ...server.settings, tools: { ...server.settings.tools, lanes: { x: look } } };
    setDocument(saved);
    expect(useLaneLooks.getState().looks).toEqual({ x: look });
    expect(changedPaths(saved, currentDocument())).toEqual([]);
  });

  it('naming a rule’s lanes leaves what another window named of others (LK9b)', async () => {
    const look = (name: string) => ({ names: { '1': name }, colors: {}, buses: {} });
    const doc = appDefaults();
    const kept = { 'watcher:old': look('Old'), 'watcher:gone': look('Gone') };
    const server = backend(1, { ...doc, tools: { ...doc.tools, lanes: kept } });
    stop = startSettingsSync();
    await waitFor(() => {
      expect(Object.keys(useLaneLooks.getState().looks)).toHaveLength(2);
    });
    // The other window: a rule of its own, since this one read the document.
    const theirs = { ...kept, 'watcher:theirs': look('Theirs') };
    server.settings = { ...server.settings, tools: { ...server.settings.tools, lanes: theirs } };
    server.revision = 2;
    useLaneLooks.getState().setLook('watcher:mine', look('Mine'));
    useLaneLooks.getState().setLook('watcher:gone', { names: {}, colors: {}, buses: {} });
    const want = {
      'watcher:old': look('Old'),
      'watcher:theirs': look('Theirs'),
      'watcher:mine': look('Mine'),
    };
    await waitFor(() => {
      expect(server.settings.tools.lanes).toEqual(want);
    });
    expect(useLaneLooks.getState().looks).toEqual(want);
  });

  it('past a hundred rules the ones changed last stay, in the document too (LK9b)', async () => {
    const look = (name: string) => ({ names: { '1': name }, colors: {}, buses: {} });
    const doc = appDefaults();
    const full = Object.fromEntries(
      Array.from({ length: 100 }, (_, k) => [`watcher:${String(k)}`, look('Old')]),
    );
    const server = backend(1, { ...doc, tools: { ...doc.tools, lanes: full } });
    stop = startSettingsSync();
    await waitFor(() => {
      expect(Object.keys(useLaneLooks.getState().looks)).toHaveLength(100);
    });
    const rules = () => Object.keys(server.settings.tools.lanes ?? {});
    useLaneLooks.getState().setLook('watcher:0', look('New'));
    await waitFor(() => {
      expect(rules().at(-1)).toBe('watcher:0'); // the oldest is the newest now
    });
    // Another window put one in the place of the oldest: with this one's there are too many.
    const theirs = { ...server.settings.tools.lanes, 'watcher:theirs': look('Theirs') };
    Reflect.deleteProperty(theirs, 'watcher:1');
    server.settings = { ...server.settings, tools: { ...server.settings.tools, lanes: theirs } };
    server.revision += 1;
    useLaneLooks.getState().setLook('watcher:mine', look('Mine'));
    await waitFor(() => {
      expect(rules().slice(-3)).toEqual(['watcher:0', 'watcher:theirs', 'watcher:mine']);
    });
    expect(rules()).toHaveLength(100);
    expect(rules()[0]).toBe('watcher:3');
  });

  it('the last look of a tool comes from the document and is not a change (SA1)', async () => {
    const doc = appDefaults();
    const saved: AppSettings = {
      ...doc,
      tools: {
        ...doc.tools,
        // As the server returns it: null where unset.
        last_style: {
          trend_line: {
            line_color: '#ff0000',
            line_width: 3,
            line_style: 'dashed',
            fill: null,
            font_size: null,
          },
        },
      },
    };
    backend(1, saved);
    stop = startSettingsSync();
    await waitFor(() => {
      expect(useDrawingStore.getState().lastStyle.trend_line?.line_color).toBe('#ff0000');
    });
    expect(changedPaths(saved, currentDocument())).toEqual([]);
  });
});
