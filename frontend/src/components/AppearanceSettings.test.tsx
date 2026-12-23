import { act, fireEvent, screen } from '@testing-library/react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { useThemeStore } from '../store/themeStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { AppearanceSettings } from './AppearanceSettings.tsx';

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
  useThemeStore.setState(useThemeStore.getInitialState());
});

const ONLY_CHART = 'This one is drawn behind the chart only.';

describe('Settings › Appearance (ER6)', () => {
  it('puts the background behind Today and Markets too, and says when it stays on the chart', () => {
    renderWithQuery(<AppearanceSettings />);
    const box = screen.getByRole('checkbox', { name: 'Behind Today and Markets too' });
    expect(box).not.toBeChecked();
    fireEvent.click(box);
    expect(useSettingsStore.getState().pageBackdrop).toBe(true);
    expect(screen.queryByText(ONLY_CHART)).toBeNull(); // the theme's colour: nothing to draw
    act(() => {
      useSettingsStore.getState().set({ backdrop: 'ghost' });
    });
    expect(screen.getByText(ONLY_CHART)).toBeInTheDocument();
    act(() => {
      useSettingsStore.getState().set({ backdrop: 'dots' });
    });
    expect(screen.queryByText(ONLY_CHART)).toBeNull();
  });

  it('offers Terminal mode on Amber terminal only, picked by hand or at night', () => {
    renderWithQuery(<AppearanceSettings />);
    const terminal = () => screen.queryByRole('checkbox', { name: 'Terminal mode' });
    expect(terminal()).toBeNull();
    act(() => {
      useThemeStore.getState().setTheme('amber');
    });
    fireEvent.click(terminal() as HTMLElement);
    expect(useSettingsStore.getState().terminalMode).toBe(true);
    act(() => {
      useThemeStore.setState({ follow: true, night: 'dark' });
    });
    expect(terminal()).toBeNull();
    act(() => {
      useThemeStore.setState({ night: 'amber' });
    });
    expect(terminal()).toBeChecked();
  });
});
