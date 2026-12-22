import { create } from 'zustand';

import { DARK_QUERY, shownTheme, useThemeStore, type Theme } from '../store/themeStore.ts';

const list = typeof window.matchMedia === 'function' ? window.matchMedia(DARK_QUERY) : null;
/** The system's colour scheme from one listener, so every component showing the theme re-renders
 *  in one commit: the chart then reads the root's new tokens. (One `matchMedia` list a component
 *  fires one by one, a commit apart: the chart repainted with the old ones.) */
const useSystemDark = create(() => ({ dark: list?.matches ?? false }));
list?.addEventListener('change', (event) => {
  useSystemDark.setState({ dark: event.matches });
});

/** The preset on screen (ER3): the picked one, or Follow Windows' day or night preset, kept live
 *  as the system's colour scheme changes. Nothing is saved when it does. */
export function useShownTheme(): Theme {
  const dark = useSystemDark((s) => s.dark);
  return useThemeStore((s) => shownTheme(s, dark));
}
