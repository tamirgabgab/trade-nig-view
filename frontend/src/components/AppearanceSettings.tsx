import { useState } from 'react';

import { shrinkImage, useBackdropImageStore } from '../store/backdropImageStore.ts';
import {
  ACCENTS,
  BLUR_MAX,
  CHART_TEXT_RANGE,
  CORRELATIONS,
  DENSITIES,
  DIM_RANGE,
  FOCUS_RINGS,
  FONTS,
  HEATMAPS,
  MOTIONS,
  NUMBER_FONTS,
  PNL_PAIRS,
  TEXT_SCALES,
  TONES,
  useSettingsStore,
  type Accent,
  type InterfaceLook,
} from '../store/settingsStore.ts';
import {
  DAY_THEMES,
  NIGHT_THEMES,
  THEME_NAMES,
  THEMES,
  useThemeStore,
} from '../store/themeStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';
import { Button } from './Button.tsx';
import { PAGE_BACKDROPS } from './backdrop.ts';
import { BackdropGallery } from './BackdropGallery.tsx';
import { format } from './formatNumber.ts';
import { GainColorFields } from './GainColorFields.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import { useShownTheme } from './useShownTheme.ts';

type Names<K extends keyof InterfaceLook> = Record<InterfaceLook[K] & string, string>;
const DENSITY_NAMES: Names<'density'> = { compact: 'Compact', comfortable: 'Comfortable' };
const MOTION_NAMES: Names<'motion'> = {
  system: 'Follow the system',
  reduced: 'Reduced',
  full: 'Full',
};
const PNL_NAMES: Names<'pnl'> = {
  green_red: 'Green up, red down',
  reverse: 'Red up, green down',
  blue_orange: 'Blue up, orange down',
  my_colors: 'My colors',
};
const TONE_NAMES: Names<'tone'> = { normal: 'Normal', bold: 'Bold' };
const CORRELATION_NAMES: Names<'correlation'> = {
  blue_orange: 'Blue and orange',
  purple_teal: 'Purple and teal',
};
const FOCUS_NAMES: Names<'focus'> = { thin: 'Thin', bold: 'Bold' };
const FONT_NAMES: Names<'font'> = {
  system: 'System',
  segoe: 'Segoe UI',
  calibri: 'Calibri',
  arial: 'Arial',
  verdana: 'Verdana',
  tahoma: 'Tahoma',
};
const NUMBER_FONT_NAMES: Names<'numberFont'> = {
  text: 'Same as the text',
  mono: 'Monospace',
  consolas: 'Consolas',
  cascadia: 'Cascadia Mono',
};
const ACCENT_NAMES: Record<Accent, string> = {
  theme: "Theme's own",
  blue: 'Blue',
  purple: 'Purple',
  teal: 'Teal',
  amber: 'Amber',
};
const HEATMAP_NAMES = { off: 'Off', subtle: 'Subtle', normal: 'Normal', strong: 'Strong' };
/** Chart text: 'follow' (Text size) or a size in px. */
const CHART_TEXTS = [
  'follow',
  ...Array.from({ length: CHART_TEXT_RANGE[1] - CHART_TEXT_RANGE[0] + 1 }, (_, i) =>
    String(CHART_TEXT_RANGE[0] + i),
  ),
];
const CHART_TEXT_NAMES = Object.fromEntries(
  CHART_TEXTS.map((t) => [
    t,
    t === 'follow' ? 'Follow text size' : `${format(Number(t), 'count')} px`,
  ]),
);

/**
 * Settings → Appearance: the theme preset, the accent, the text size, what is drawn behind the
 * chart (with the user's image, dimmed and blurred), the watermark, the Market pulse and the
 * watchlist heatmap; and the interface (DEF3): density, motion, the gain and loss colours, the
 * focus ring, the fonts and the chart's text. Every change applies at once.
 */
export function AppearanceSettings() {
  const theme = useShownTheme();
  const look = useThemeStore();
  const settings = useSettingsStore();
  const image = useBackdropImageStore((s) => s.image);
  const setImage = useBackdropImageStore((s) => s.setImage);
  const [imageError, setImageError] = useState<string | null>(null);

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Theme</legend>
        <div className={styles.swatches}>
          {THEMES.map((t) => (
            <label key={t} className={styles.swatch}>
              <input
                type="radio"
                name="theme"
                checked={theme === t}
                onChange={() => {
                  look.setTheme(t);
                }}
              />
              {/* A small chart in that theme (UX5): its background, text and candles. */}
              <span
                className={styles.preview}
                data-theme={t}
                data-pnl={settings.pnl}
                aria-hidden="true"
              >
                Aa
                <span className={styles.candle} data-dir="up" />
                <span className={styles.candle} data-dir="down" />
                <span className={styles.candle} data-dir="up" />
              </span>
              <span className={styles.themeName}>{THEME_NAMES[t]}</span>
            </label>
          ))}
        </div>
        <label className={`${panel.check} ${styles.follow}`}>
          <input
            type="checkbox"
            checked={look.follow}
            onChange={(event) => {
              look.setFollow(event.target.checked);
            }}
          />
          Follow Windows
        </label>
        <SettingChoice
          id="settings-day-theme"
          label="By day"
          value={look.day}
          all={DAY_THEMES}
          names={THEME_NAMES}
          onChange={look.setDay}
        />
        <SettingChoice
          id="settings-night-theme"
          label="At night"
          value={look.night}
          all={NIGHT_THEMES}
          names={THEME_NAMES}
          onChange={look.setNight}
        />
        <p className={styles.hint}>
          {look.follow
            ? `Windows is ${theme === look.night ? 'dark' : 'light'} now: ${THEME_NAMES[theme]}. A swatch or the sun/moon button picks by hand.`
            : 'The sun/moon button switches between these two.'}
        </p>
        {(look.follow ? look.night : look.theme) === 'amber' && (
          <>
            <label className={`${panel.check} ${styles.follow}`}>
              <input
                type="checkbox"
                checked={settings.terminalMode}
                onChange={(event) => {
                  settings.set({ terminalMode: event.target.checked });
                }}
              />
              Terminal mode
            </label>
            <p className={styles.hint}>
              On Amber terminal: monospace numbers, and amber candles, hollow when they rise and dim
              when they fall. Your numbers font and candle colors come back when it is off.
            </p>
          </>
        )}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Accent</legend>
        <div className={styles.swatches}>
          {ACCENTS.map((a) => (
            <label key={a} className={styles.swatch}>
              <input
                type="radio"
                name="accent"
                checked={settings.accent === a}
                onChange={() => {
                  settings.set({ accent: a });
                }}
              />
              <span className={styles.dot} data-accent={a} aria-hidden="true" />
              {ACCENT_NAMES[a]}
            </label>
          ))}
        </div>
      </fieldset>
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor="settings-text" className={panel.label}>
          Text size
        </label>
        <select
          id="settings-text"
          className={panel.control}
          value={settings.textScale}
          onChange={(event) => {
            const scale = TEXT_SCALES.find((t) => t === Number(event.target.value));
            if (scale !== undefined) settings.set({ textScale: scale });
          }}
        >
          {TEXT_SCALES.map((t) => (
            <option key={t} value={t}>
              {format(Math.round(t * 100), 'count')}%
            </option>
          ))}
        </select>
      </div>
      <SettingChoice
        id="settings-chart-text"
        label="Chart text"
        value={settings.chartText === null ? 'follow' : String(settings.chartText)}
        all={CHART_TEXTS}
        names={CHART_TEXT_NAMES}
        onChange={(t) => {
          settings.set({ chartText: t === 'follow' ? null : Number(t) });
        }}
      />
      <SettingChoice
        id="settings-font"
        label="Font"
        value={settings.font}
        all={FONTS}
        names={FONT_NAMES}
        onChange={(font) => {
          settings.set({ font });
        }}
      />
      <SettingChoice
        id="settings-number-font"
        label="Numbers font"
        value={settings.numberFont}
        all={NUMBER_FONTS}
        names={NUMBER_FONT_NAMES}
        onChange={(numberFont) => {
          settings.set({ numberFont });
        }}
      />
      <SettingChoice
        id="settings-density"
        label="Density"
        value={settings.density}
        all={DENSITIES}
        names={DENSITY_NAMES}
        onChange={(density) => {
          settings.set({ density });
        }}
      />
      <SettingChoice
        id="settings-motion"
        label="Motion"
        value={settings.motion}
        all={MOTIONS}
        names={MOTION_NAMES}
        onChange={(motion) => {
          settings.set({ motion });
        }}
      />
      <SettingChoice
        id="settings-focus"
        label="Focus ring"
        value={settings.focus}
        all={FOCUS_RINGS}
        names={FOCUS_NAMES}
        onChange={(focus) => {
          settings.set({ focus });
        }}
      />
      <SettingChoice
        id="settings-pnl"
        label="Gain and loss colors"
        value={settings.pnl}
        all={PNL_PAIRS}
        names={PNL_NAMES}
        onChange={(pnl) => {
          settings.set({ pnl });
        }}
      />
      {settings.pnl === 'my_colors' && <GainColorFields />}
      <SettingChoice
        id="settings-tone"
        label="Gain and loss text"
        value={settings.tone}
        all={TONES}
        names={TONE_NAMES}
        onChange={(tone) => {
          settings.set({ tone });
        }}
      />
      <SettingChoice
        id="settings-correlation"
        label="Correlation colors"
        value={settings.correlation}
        all={CORRELATIONS}
        names={CORRELATION_NAMES}
        onChange={(correlation) => {
          settings.set({ correlation });
        }}
      />
      {settings.pnl === 'blue_orange' && (
        <p className={styles.hint}>
          Purple and teal while gains and losses are blue and orange, so the two never mix.
        </p>
      )}
      <BackdropGallery
        value={settings.backdrop}
        onChange={(backdrop) => {
          if (backdrop !== null) settings.set({ backdrop });
        }}
      />
      <p className={styles.hint}>
        A chart can have its own instead: right-click it › Background of this chart…
      </p>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.pageBackdrop}
          onChange={(event) => {
            settings.set({ pageBackdrop: event.target.checked });
          }}
        />
        Behind Today and Markets too
      </label>
      {settings.pageBackdrop &&
        settings.backdrop !== 'solid' &&
        !PAGE_BACKDROPS.has(settings.backdrop) && (
          <p className={styles.hint}>This one is drawn behind the chart only.</p>
        )}
      {settings.backdrop === 'ghost' && (
        <p className={styles.hint}>Decorative: the whole history, not on the time axis.</p>
      )}
      {settings.backdrop === 'ticker' && (
        <p className={styles.hint}>One tape, on the active chart, under the volume.</p>
      )}
      {settings.backdrop === 'regime' && (
        <p className={styles.hint}>
          Trend in blue, mean reversion in orange, by the variance-ratio test at 5%; nothing where
          the test finds no evidence. Not drawn while the Regime indicator is shown on the chart.
        </p>
      )}
      {settings.backdrop === 'image' && (
        <div className={styles.image}>
          <div className={styles.imageRow}>
            <label className={panel.secondary}>
              {image === null ? 'Choose an image…' : 'Replace the image…'}
              <input
                type="file"
                accept="image/*"
                className="visually-hidden"
                aria-label="Choose a background image"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  event.target.value = '';
                  if (file === undefined) return;
                  shrinkImage(file).then(
                    (url) => {
                      try {
                        setImage(url); // saved to localStorage at once: a full store throws
                        setImageError(null);
                      } catch {
                        setImage(image);
                        setImageError('That image is too large to keep in this browser.');
                      }
                    },
                    () => {
                      setImageError('Could not read that file as an image.');
                    },
                  );
                }}
              />
            </label>
            {image !== null && (
              <Button
                onClick={() => {
                  setImage(null);
                }}
              >
                Remove image
              </Button>
            )}
          </div>
          {imageError !== null && (
            <p className={panel.error} role="alert">
              {imageError}
            </p>
          )}
          <p className={styles.hint}>The image stays in this browser; nothing is uploaded.</p>
          <label className={styles.range}>
            Dim
            <input
              type="range"
              min={DIM_RANGE[0]}
              max={DIM_RANGE[1]}
              step={0.05}
              value={settings.imageDim}
              onChange={(event) => {
                settings.set({ imageDim: Number(event.target.value) });
              }}
            />
            <span>{Math.round(settings.imageDim * 100)}%</span>
          </label>
          <label className={styles.range}>
            Blur
            <input
              type="range"
              min={0}
              max={BLUR_MAX}
              step={1}
              value={settings.imageBlur}
              onChange={(event) => {
                settings.set({ imageBlur: Number(event.target.value) });
              }}
            />
            <span>{settings.imageBlur} px</span>
          </label>
        </div>
      )}
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.watermark}
          onChange={(event) => {
            settings.set({ watermark: event.target.checked });
          }}
        />
        Symbol watermark
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.pulse}
          onChange={(event) => {
            settings.set({ pulse: event.target.checked });
          }}
        />
        Market pulse (tint by the latest change)
      </label>
      <SettingChoice
        id="settings-heatmap"
        label="Watchlist heatmap"
        value={settings.heatmap}
        all={HEATMAPS}
        names={HEATMAP_NAMES}
        onChange={(heatmap) => {
          settings.set({ heatmap });
        }}
      />
    </>
  );
}
