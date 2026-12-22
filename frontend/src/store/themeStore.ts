import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

/** The light presets (styles/tokens.css): Follow Windows' day. */
export const DAY_THEMES = ['light', 'paper'] as const;
/** The dark presets: Follow Windows' night. */
export const NIGHT_THEMES = ['dark', 'midnight', 'graphite', 'amber', 'contrast', 'black'] as const;
export type DayTheme = (typeof DAY_THEMES)[number];
export type NightTheme = (typeof NIGHT_THEMES)[number];
export type Theme = DayTheme | NightTheme;
/** Every preset, in the swatches' order. */
export const THEMES: readonly Theme[] = [
  'dark',
  'light',
  'midnight',
  'graphite',
  'amber',
  'paper',
  'contrast',
  'black',
];

export const THEME_NAMES: Record<Theme, string> = {
  dark: 'Dark',
  light: 'Light',
  midnight: 'Midnight',
  graphite: 'Graphite',
  amber: 'Amber terminal',
  paper: 'Paper',
  contrast: 'High contrast',
  black: 'True black',
};

/** Light-background presets (the rest are dark). */
export const isLightTheme = (theme: Theme): theme is DayTheme =>
  (DAY_THEMES as readonly Theme[]).includes(theme);

const list =
  typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-color-scheme: dark)')
    : null;
/** The system's colour scheme (Windows' "Choose your mode") from one listener, so every component
 *  showing the theme re-renders in one commit: the chart then reads the root's new tokens. (A
 *  `matchMedia` list per component fires one by one: the chart repainted with the old ones.) */
export const useSystemDark = create(() => ({ dark: list?.matches ?? false }));
list?.addEventListener('change', (event) => {
  useSystemDark.setState({ dark: event.matches });
});
const systemDark = () => useSystemDark.getState().dark;

interface Picks {
  /** The preset picked by hand. */
  theme: Theme;
  /** ER3: show `night` while the system is dark and `day` while it is light, not `theme`. */
  follow: boolean;
  day: DayTheme;
  night: NightTheme;
}

export interface ThemeState extends Picks {
  /** A preset picked by hand: following the system stops. */
  setTheme: (theme: Theme) => void;
  /** Off: the preset shown now stays, picked by hand. */
  setFollow: (on: boolean) => void;
  setDay: (day: DayTheme) => void;
  setNight: (night: NightTheme) => void;
  /** The top-bar sun/moon: the other family's preset (the day's or the night's), by hand. */
  toggleTheme: () => void;
}

/** The preset on screen: the picked one, or the day's or the night's by the system. */
export const shownTheme = (s: Picks, dark: boolean): Theme =>
  s.follow ? (dark ? s.night : s.day) : s.theme;

/** Only known presets survive from storage (anything else is its default). */
export function sanitizePersisted(persisted: unknown): Picks {
  const at = (key: string) => (isRecord(persisted) ? persisted[key] : undefined);
  return {
    theme: THEMES.find((t) => t === at('theme')) ?? 'dark',
    follow: at('follow') === true,
    day: DAY_THEMES.find((t) => t === at('day')) ?? 'light',
    night: NIGHT_THEMES.find((t) => t === at('night')) ?? 'dark',
  };
}

/** The theme presets (dark by default), remembered between visits. */
export const useThemeStore = create<ThemeState>()(
  persist(
    (set) => ({
      ...sanitizePersisted(undefined),
      setTheme: (theme) => {
        set({ theme, follow: false });
      },
      setFollow: (on) => {
        set((s) => ({ follow: on, theme: shownTheme(s, systemDark()) }));
      },
      setDay: (day) => {
        set({ day });
      },
      setNight: (night) => {
        set({ night });
      },
      toggleTheme: () => {
        set((s) => ({
          follow: false,
          theme: isLightTheme(shownTheme(s, systemDark())) ? s.night : s.day,
        }));
      },
    }),
    {
      name: 'chartlab.theme',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: ({ theme, follow, day, night }) => ({ theme, follow, day, night }),
      migrate: (persisted) => sanitizePersisted(persisted),
      merge: (persisted, current) => ({ ...current, ...sanitizePersisted(persisted) }),
    },
  ),
);
