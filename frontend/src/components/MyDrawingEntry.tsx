import { TOOL_LABELS } from '../drawings/manager.ts';
import type { DrawingType, LineStyle } from '../drawings/types.ts';
import { LINE_WIDTHS, OUTPUT_LINE_STYLES } from '../store/indicatorStore.ts';
import { useMyDefaults, type DrawingDefault } from '../store/myDefaultsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { MyDefaultDelete } from './MyDefaultDelete.tsx';
import { DASH_LABELS } from './myIndicatorDefaults.ts';
import styles from './SettingsDialog.module.css';

const FONT_SIZES = [10, 12, 14, 18, 24, 32];

/** One drawing tool's my default in Settings › Indicators & drawings (DEF10), to change or delete. */
export function MyDrawingEntry({ type, mine }: { type: DrawingType; mine: DrawingDefault }) {
  const saveDrawing = useMyDefaults((s) => s.saveDrawing);
  const label = TOOL_LABELS[type];
  const edit = (change: Partial<DrawingDefault>) => {
    saveDrawing(type, { ...mine, ...change });
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>{label}</legend>
      <div className={panel.styleRow}>
        <span className={panel.label}>Color</span>
        <input
          type="color"
          className={panel.color}
          aria-label={`${label} color`}
          value={mine.line_color}
          onChange={(event) => {
            edit({ line_color: event.target.value });
          }}
        />
        {type !== 'text' && (
          <select
            className={panel.control}
            aria-label={`${label} line width`}
            value={mine.line_width}
            onChange={(event) => {
              edit({ line_width: Number(event.target.value) });
            }}
          >
            {LINE_WIDTHS.map((w) => (
              <option key={w} value={w}>
                {w}px
              </option>
            ))}
          </select>
        )}
        {type !== 'text' && (
          <select
            className={panel.control}
            aria-label={`${label} line style`}
            value={mine.line_style}
            onChange={(event) => {
              edit({
                line_style: OUTPUT_LINE_STYLES.find((l) => l === event.target.value) ?? 'solid',
              });
            }}
          >
            {OUTPUT_LINE_STYLES.map((l: LineStyle) => (
              <option key={l} value={l}>
                {DASH_LABELS[l]}
              </option>
            ))}
          </select>
        )}
      </div>
      {mine.fill !== undefined && (
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={mine.fill}
            onChange={(event) => {
              edit({ fill: event.target.checked });
            }}
          />
          Fill the inside
        </label>
      )}
      {mine.font_size !== undefined && (
        <div className={`${panel.field} ${styles.wide}`}>
          <label htmlFor={`mine-${type}-size`} className={panel.label}>
            Font size
          </label>
          <select
            id={`mine-${type}-size`}
            className={panel.control}
            value={mine.font_size}
            onChange={(event) => {
              edit({ font_size: Number(event.target.value) });
            }}
          >
            {FONT_SIZES.map((size) => (
              <option key={size} value={size}>
                {size}px
              </option>
            ))}
          </select>
        </div>
      )}
      <MyDefaultDelete
        name={label}
        forget={() => {
          saveDrawing(type, null);
        }}
        restore={() => {
          saveDrawing(type, mine);
        }}
      />
    </fieldset>
  );
}
