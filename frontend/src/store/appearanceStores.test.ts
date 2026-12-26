import { CALCULATIONS_DEFAULTS } from './calcSettings.ts';
import { NOTIFICATION_DEFAULTS } from './notificationSettings.ts';
import { sanitizePersisted as sanitizeSettings, useSettingsStore } from './settingsStore.ts';
import {
  useSystemDark,
  sanitizePersisted as sanitizeTheme,
  shownTheme,
  useThemeStore,
} from './themeStore.ts';

describe('appearance settings from storage', () => {
  it('keeps known values and defaults the rest', () => {
    const s = sanitizeSettings({
      accent: 'teal',
      textScale: 1.25,
      backdrop: 'topo',
      watermark: false,
      imageDim: 0.9,
      imageBlur: 4,
    });
    expect(s).toMatchObject({
      accent: 'teal',
      textScale: 1.25,
      backdrop: 'topo',
      watermark: false,
      pulse: true,
      heatmap: 'normal',
      quietVolume: true,
      imageDim: 0.9,
      imageBlur: 4,
    });
    expect(
      sanitizeSettings({
        accent: 'pink',
        textScale: 3,
        backdrop: 'video',
        imageDim: 0.2,
        imageBlur: 99,
        heatmap: 'loud',
        density: 'airy',
        chartText: 30,
      }),
    ).toMatchObject({
      heatmap: 'normal',
      density: 'compact',
      chartText: null,
      accent: 'theme',
      textScale: 1,
      backdrop: 'solid',
      imageDim: 0.85,
      imageBlur: 0,
    });
  });

  it("keeps ER6's two switches on only when stored as true", () => {
    expect(sanitizeSettings({})).toMatchObject({ pageBackdrop: false, terminalMode: false });
    expect(sanitizeSettings({ pageBackdrop: true, terminalMode: true })).toMatchObject({
      pageBackdrop: true,
      terminalMode: true,
    });
    expect(sanitizeSettings({ pageBackdrop: 'yes', terminalMode: 1 })).toMatchObject({
      pageBackdrop: false,
      terminalMode: false,
    });
  });

  it("reads the local copy's blue saved before ER3 as the theme's own, and a later one as blue", async () => {
    for (const [version, accent] of [
      [1, 'theme'],
      [2, 'blue'],
    ] as const) {
      localStorage.setItem(
        'chartlab.settings',
        JSON.stringify({ state: { accent: 'blue' }, version }),
      );
      await useSettingsStore.persist.rehydrate();
      expect(useSettingsStore.getState().accent).toBe(accent);
    }
    localStorage.removeItem('chartlab.settings');
    useSettingsStore.setState({ accent: 'theme' });
  });

  it("reads the local copy's rate of 0 saved before BT1 as the new default, and a later one as 0", async () => {
    for (const [version, rate, read] of [
      [2, 0, 2],
      [2, 3, 3],
      [3, 0, 0],
    ] as const) {
      localStorage.setItem(
        'chartlab.settings',
        JSON.stringify({ state: { calculations: { risk_free_pct: rate } }, version }),
      );
      await useSettingsStore.persist.rehydrate();
      expect(useSettingsStore.getState().calculations.risk_free_pct).toBe(read);
    }
    localStorage.removeItem('chartlab.settings');
    useSettingsStore.setState({ calculations: CALCULATIONS_DEFAULTS });
  });

  it("reads the local copy's 30 days of notifications saved before WV6 as the new default", async () => {
    for (const [version, days, read] of [
      [3, 30, 365],
      [3, 60, 60],
      [4, 30, 30],
    ] as const) {
      localStorage.setItem(
        'chartlab.settings',
        JSON.stringify({ state: { notifications: { inbox_days: days } }, version }),
      );
      await useSettingsStore.persist.rehydrate();
      expect(useSettingsStore.getState().notifications.inbox_days).toBe(read);
    }
    localStorage.removeItem('chartlab.settings');
    useSettingsStore.setState({ notifications: NOTIFICATION_DEFAULTS });
  });

  it('reads an old on/off heatmap as Normal or Off, and keeps the DEF3 look (DEF3)', () => {
    expect(sanitizeSettings({ heatmap: true }).heatmap).toBe('normal');
    expect(sanitizeSettings({ heatmap: false }).heatmap).toBe('off');
    expect(
      sanitizeSettings({
        heatmap: 'strong',
        density: 'comfortable',
        motion: 'full',
        pnl: 'reverse',
        focus: 'bold',
        font: 'verdana',
        numberFont: 'cascadia',
        chartText: 14,
        correlation: 'purple_teal',
        tone: 'bold',
      }),
    ).toMatchObject({
      heatmap: 'strong',
      density: 'comfortable',
      motion: 'full',
      pnl: 'reverse',
      focus: 'bold',
      font: 'verdana',
      numberFont: 'cascadia',
      chartText: 14,
      correlation: 'purple_teal',
      tone: 'bold',
    });
  });

  it('keeps a known theme preset, and the sun/moon toggles between the light and dark families', () => {
    const picks = { follow: false, day: 'light', night: 'dark' };
    expect(sanitizeTheme({ theme: 'midnight' })).toEqual({ theme: 'midnight', ...picks });
    expect(sanitizeTheme({ theme: 'neon', follow: 1, day: 'dark', night: 'paper' })).toEqual({
      theme: 'dark',
      ...picks,
    });
    useThemeStore.setState({ theme: 'paper', follow: false, day: 'light', night: 'dark' });
    useThemeStore.getState().toggleTheme();
    expect(useThemeStore.getState().theme).toBe('dark');
    useThemeStore.setState({ theme: 'amber' });
    useThemeStore.getState().toggleTheme();
    expect(useThemeStore.getState().theme).toBe('light');
    // ER3: to the other family's own preset.
    useThemeStore.setState({ theme: 'contrast', day: 'paper', night: 'black' });
    useThemeStore.getState().toggleTheme();
    expect(useThemeStore.getState().theme).toBe('paper');
    useThemeStore.getState().toggleTheme();
    expect(useThemeStore.getState().theme).toBe('black');
  });

  it("follows the system's colour scheme, and a pick by hand stops it (ER3)", () => {
    const system = (dark: boolean) => {
      useSystemDark.setState({ dark });
    };
    system(true);
    const s = () => useThemeStore.getState();
    useThemeStore.setState({ theme: 'graphite', follow: false, day: 'paper', night: 'midnight' });
    s().setFollow(true);
    expect(shownTheme(s(), true)).toBe('midnight');
    expect(shownTheme(s(), false)).toBe('paper');
    // Off: what Windows shows now stays, picked by hand.
    system(false);
    s().setFollow(false);
    expect(s()).toMatchObject({ follow: false, theme: 'paper' });
    // The sun/moon while following: the other family, by hand.
    s().setFollow(true);
    system(true);
    s().toggleTheme();
    expect(s()).toMatchObject({ follow: false, theme: 'paper' });
    s().setFollow(true);
    s().setTheme('amber');
    expect(s()).toMatchObject({ follow: false, theme: 'amber' });
    system(false);
  });
});
