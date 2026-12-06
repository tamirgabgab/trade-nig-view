import { GENERAL_DEFAULTS } from './generalSettings.ts';
import { useSettingsStore } from './settingsStore.ts';
import { appDefaults, resetSettingsSync, startSettingsSync } from './settingsSync.ts';
import { startAtStartPlace } from './startPlace.ts';
import { useUiStore } from './uiStore.ts';
import { jsonResponse } from '../test/render.tsx';

beforeEach(() => {
  localStorage.clear();
  resetSettingsSync();
  window.location.hash = '';
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useUiStore.setState(useUiStore.getInitialState());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('startAtStartPlace (DEF3)', () => {
  it('the user’s own edits in Settings never move the app', () => {
    const stop = startAtStartPlace();
    expect(useUiStore.getState().view).toBe('chart');
    useSettingsStore.getState().set({ general: { ...GENERAL_DEFAULTS, startView: 'markets' } });
    expect(useUiStore.getState().view).toBe('chart');
    stop();
  });

  it('the document that arrives from app.db applies once', async () => {
    const settings = appDefaults();
    settings.general = { ...settings.general, start_view: 'markets' };
    vi.stubGlobal(
      'fetch',
      vi.fn(() => jsonResponse({ revision: 3, settings })),
    );
    const stop = startAtStartPlace();
    const stopSync = startSettingsSync();
    await vi.waitFor(() => {
      expect(useUiStore.getState().view).toBe('markets');
    });
    useSettingsStore.getState().set({ general: { ...GENERAL_DEFAULTS, startView: 'planner' } });
    expect(useUiStore.getState().view).toBe('markets');
    stopSync();
    stop();
  });
});
