import { useBackdropImageStore } from '../store/backdropImageStore.ts';
import { useSettingsStore, type Backdrop } from '../store/settingsStore.ts';
import { PATTERNS, topoPaths } from './backdrop.ts';
import styles from './BackdropGallery.module.css';
import backdropStyles from './ChartBackdrop.module.css';
import panel from './IndicatorSettingsPanel.module.css';
import dialog from './SettingsDialog.module.css';

const BACKDROP_NAMES: Record<Backdrop, string> = {
  solid: 'Solid',
  gradient: 'Gradient',
  topo: 'Topo lines',
  dots: 'Dots',
  blueprint: 'Blueprint',
  grain: 'Grain',
  hatch: 'Hatch',
  ghost: 'Ghost history',
  image: 'My image',
  candles: 'Drifting candles',
  ticker: 'Ticker tape',
  aurora: 'Aurora',
  regime: 'Regime',
};

/** The backgrounds by kind (ER2, the user's layout B): every one once (BackdropGallery.test). */
const BACKDROP_GROUPS: readonly (readonly [string, readonly Backdrop[]])[] = [
  ['Plain', ['solid', 'gradient']],
  ['Patterns', ['topo', 'dots', 'blueprint', 'grain', 'hatch']],
  ['Picture', ['ghost', 'image']],
  ['Animated', ['candles', 'ticker', 'aurora']],
  ["Data, from the chart's own bars", ['regime']],
];

/** A tile's box; the topographic lines are the backdrop's own, drawn in it. */
const W = 160;
const H = 90;
const TOPO = topoPaths(W, H);
/** A stand-in history for Ghost's tile (the real one is the symbol's weekly closes). */
const GHOST = `M0 ${String(H)} L0 72 L24 63 L44 68 L64 50 L88 56 L108 36 L128 43 L${String(W)} 20 L${String(W)} ${String(H)} Z`;
/** What the animated ones and Regime look like standing still (their real drawing is a canvas or
 *  the chart's primitive). */
const STILLS: Partial<Record<Backdrop, string | undefined>> = {
  candles: styles.candles,
  aurora: styles.aurora,
  regime: styles.regime,
};

/** A small picture of `kind` behind three candles, drawn by the backdrop's own CSS where it can. */
function Tile({ kind }: { kind: Backdrop }) {
  const image = useBackdropImageStore((s) => s.image);
  const imageDim = useSettingsStore((s) => s.imageDim);
  return (
    <span className={styles.tile} aria-hidden="true">
      <span className={[backdropStyles.backdrop, PATTERNS[kind] ?? ''].join(' ')}>
        {kind === 'grain' && <span className={backdropStyles.grain} />}
        {kind === 'topo' && (
          <svg
            className={backdropStyles.svg}
            viewBox={`0 0 ${String(W)} ${String(H)}`}
            preserveAspectRatio="xMidYMid slice"
          >
            {TOPO.map((d, i) => (
              <path key={i} className={backdropStyles.topo} d={d} />
            ))}
          </svg>
        )}
        {kind === 'ghost' && (
          <svg
            className={backdropStyles.svg}
            viewBox={`0 0 ${String(W)} ${String(H)}`}
            preserveAspectRatio="none"
          >
            <path className={backdropStyles.ghost} d={GHOST} />
          </svg>
        )}
        {kind === 'image' &&
          (image === null ? (
            <span className={styles.noImage} />
          ) : (
            <>
              <span className={backdropStyles.image} style={{ backgroundImage: `url(${image})` }} />
              <span className={backdropStyles.dim} style={{ opacity: imageDim }} />
            </>
          ))}
        {STILLS[kind] !== undefined && <span className={STILLS[kind]} />}
        {kind === 'ticker' && <span className={styles.ticker}>AAPL SPY NVDA MSFT BTC</span>}
      </span>
      <span className={styles.marks}>
        <span className={dialog.candle} data-dir="up" />
        <span className={dialog.candle} data-dir="down" />
        <span className={dialog.candle} data-dir="up" />
      </span>
    </span>
  );
}

/**
 * Settings › Appearance › Chart background as tiles by kind (ER2): each tile is the background's
 * own picture, and a click applies it at once, as every setting here does (no preview to undo:
 * the dialog covers most of the chart).
 */
export function BackdropGallery() {
  const backdrop = useSettingsStore((s) => s.backdrop);
  const set = useSettingsStore((s) => s.set);
  return (
    <fieldset className={`${dialog.group} ${styles.gallery}`}>
      <legend className={panel.label}>Chart background</legend>
      {BACKDROP_GROUPS.map(([title, kinds]) => (
        <div key={title}>
          <div className={styles.title}>{title}</div>
          <div className={styles.tiles}>
            {kinds.map((kind) => (
              <label key={kind} className={styles.choice}>
                <input
                  type="radio"
                  name="backdrop"
                  checked={backdrop === kind}
                  onChange={() => {
                    set({ backdrop: kind });
                  }}
                />
                <Tile kind={kind} />
                <span className={styles.name}>{BACKDROP_NAMES[kind]}</span>
              </label>
            ))}
          </div>
        </div>
      ))}
    </fieldset>
  );
}
