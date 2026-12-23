import { useSettingsStore } from '../store/settingsStore.ts';
import { shownTheme, useSystemDark, useThemeStore, type Theme } from '../store/themeStore.ts';

/** The preset on screen (ER3): the picked one, or Follow Windows' day or night preset, kept live
 *  as the system's colour scheme changes. Nothing is saved when it does. */
export function useShownTheme(): Theme {
  const dark = useSystemDark((s) => s.dark);
  return useThemeStore((s) => shownTheme(s, dark));
}

/** Terminal mode (ER6): Settings' switch, while Amber terminal is the preset on screen. */
export function useTerminal(): boolean {
  const theme = useShownTheme();
  return useSettingsStore((s) => s.terminalMode) && theme === 'amber';
}
