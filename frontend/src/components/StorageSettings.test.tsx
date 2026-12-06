import { act, fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { EQUITY_WORLDS_KEY } from '../store/browserStore.ts';
import { STORAGE_DEFAULTS } from '../store/dataSettings.ts';
import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { resetSettingsSync } from '../store/settingsSync.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { StorageSettings } from './StorageSettings.tsx';

const posts: string[] = [];

beforeEach(() => {
  posts.length = 0;
  localStorage.clear();
  resetSettingsSync();
  useSettingsStore.setState({ storage: STORAGE_DEFAULTS, general: GENERAL_DEFAULTS });
  useUiStore.setState(useUiStore.getInitialState());
  const cleared = (path: string, bars: number, undo: boolean) => () => {
    posts.push(path);
    return jsonResponse({ bars, can_undo: undo });
  };
  stubApi({
    '/api/bars-cache/clear': cleared('clear', 1234, true),
    '/api/bars-cache/undo': cleared('undo', 1234, false),
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Settings › Storage (DEF5)', () => {
  it('shows what the files take on disk', async () => {
    renderWithQuery(<StorageSettings />);
    expect(await screen.findByText('2.50 MB')).toBeVisible(); // app.db
    expect(screen.getByText('480 MB')).toBeVisible(); // bars.db
    expect(screen.getByText('12 MB')).toBeVisible(); // the backups
  });

  it('asks before Clear the bars cache (a bulk action), and its Undo puts the bars back', async () => {
    renderWithQuery(<StorageSettings />);
    await userEvent.click(screen.getByRole('button', { name: 'Clear the bars cache' }));
    expect(posts).toEqual([]);
    const ask = useUiStore.getState().ask;
    expect(ask?.confirmLabel).toBe('Clear the bars cache');
    act(() => {
      ask?.run();
    });
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Cleared 1,234 bars.');
    });
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    await waitFor(() => {
      expect(useUiStore.getState().toast?.message).toBe('Put 1,234 bars back.');
    });
    expect(posts).toEqual(['clear', 'undo']);
  });

  it('clears at once under Ask before: Never', async () => {
    useSettingsStore.setState({ general: { ...GENERAL_DEFAULTS, confirm: 'never' } });
    renderWithQuery(<StorageSettings />);
    await userEvent.click(screen.getByRole('button', { name: 'Clear the bars cache' }));
    await waitFor(() => {
      expect(posts).toEqual(['clear']);
    });
    expect(useUiStore.getState().ask).toBeNull();
  });

  it('applies the backup policy and the limits at once', () => {
    renderWithQuery(<StorageSettings />);
    fireEvent.change(screen.getByLabelText('Back app.db up'), { target: { value: '3' } });
    expect(useSettingsStore.getState().storage.backup_hour).toBe(3);
    const daily = screen.getByLabelText('Keep daily');
    fireEvent.change(daily, { target: { value: '14' } });
    fireEvent.blur(daily);
    const memory = screen.getByLabelText('Memory a request may use (GB)');
    fireEvent.change(memory, { target: { value: '4' } });
    fireEvent.blur(memory);
    // Out of range: refused, the field says why, the setting stays.
    const bars = screen.getByLabelText('Bars a strategy run reads');
    fireEvent.change(bars, { target: { value: '10' } });
    fireEvent.blur(bars);
    expect(useSettingsStore.getState().storage).toMatchObject({
      keep_daily: 14,
      memory_gb: 4,
      history_bars: STORAGE_DEFAULTS.history_bars,
    });
  });

  it('shows why a second folder is refused, and keeps the saved one', async () => {
    stubApi({
      '/api/settings': (_url, init) =>
        init?.method === 'PUT'
          ? jsonResponse(
              { detail: 'The folder Z:\\x does not exist.', status: 422, code: 'backup_folder' },
              422,
            )
          : jsonResponse({ revision: 1, settings: {} }),
    });
    renderWithQuery(<StorageSettings />);
    const folder = screen.getByLabelText('Second backup folder');
    fireEvent.change(folder, { target: { value: 'Z:\\x' } });
    fireEvent.blur(folder);
    expect(await screen.findByRole('alert')).toHaveTextContent('does not exist');
    expect(useSettingsStore.getState().storage.backup_dir).toBeNull();
  });

  it('lists what this browser keeps, and forgets the layout state with Undo', async () => {
    localStorage.setItem(EQUITY_WORLDS_KEY, '{"key":"k","result":{}}');
    usePanelWidthStore.getState().setWidth('sidebar', 420);
    const widths = usePanelWidthStore.getState().sidebar;
    renderWithQuery(<StorageSettings />);
    expect(screen.getByText(EQUITY_WORLDS_KEY)).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: 'Forget local layout state' }));
    act(() => {
      useUiStore.getState().ask?.run();
    });
    expect(localStorage.getItem(EQUITY_WORLDS_KEY)).toBeNull();
    expect(usePanelWidthStore.getState().sidebar).not.toBe(widths);
    expect(screen.queryByText(EQUITY_WORLDS_KEY)).toBeNull();
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    expect(localStorage.getItem(EQUITY_WORLDS_KEY)).not.toBeNull();
    expect(usePanelWidthStore.getState().sidebar).toBe(widths);
  });
});
