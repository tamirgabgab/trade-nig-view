import { waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { AppSettings } from '../api/settings.ts';
import { jsonResponse, stubApi } from '../test/render.tsx';
import { useMyDefaults } from './myDefaultsStore.ts';
import {
  appDefaults,
  changedPaths,
  currentDocument,
  importSettings,
  overlay,
  resetSettingsSync,
  startSettingsSync,
} from './settingsSync.ts';
import { useSettingsStore } from './settingsStore.ts';
import { useThemeStore } from './themeStore.ts';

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
        if (body.settings.appearance.theme === ('neon' as never)) {
          return jsonResponse({ detail: 'theme: neon', status: 422, code: 'invalid' }, 422);
        }
        server.revision += 1;
        server.settings = body.settings;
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
});

afterEach(() => {
  stop();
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
});
