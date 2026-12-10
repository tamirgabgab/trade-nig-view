import {
  optionLabel,
  useIndicatorList,
  type IndicatorInfo,
  type ParamValue,
} from '../api/indicators.ts';
import { TOOL_LABELS } from '../drawings/manager.ts';
import type { MagnetMode } from '../drawings/snap.ts';
import type { DrawingType, LineStyle } from '../drawings/types.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { LINE_WIDTHS, OUTPUT_LINE_STYLES, type OutputStyle } from '../store/indicatorStore.ts';
import {
  useMyDefaults,
  type DrawingDefault,
  type IndicatorDefault,
} from '../store/myDefaultsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { checked, isSet } from './myIndicatorDefaults.ts';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';

const MAGNETS: { id: MagnetMode; label: string }[] = [
  { id: 'off', label: 'Off' },
  { id: 'weak', label: 'Weak (near a bar’s price)' },
  { id: 'strong', label: 'Strong (always a bar’s price)' },
];
const DASHES = { solid: 'Solid', dashed: 'Dashed', dotted: 'Dotted' } as const;
const FONT_SIZES = [10, 12, 14, 18, 24, 32];

/**
 * Settings › Indicators & drawings (DEF10, ADR 0139): the drawing tools' options, the indicator
 * favourites, and my defaults of the indicators and the drawing tools (saved from their settings
 * panels), each with only what differs from the app, to edit or delete. A default is copied into
 * a new indicator or drawing; what is already on a chart, in a layout or the default chart keeps
 * its own values.
 */
export function IndicatorsDrawingsSettings() {
  const magnet = useDrawingStore((s) => s.magnet);
  const stay = useDrawingStore((s) => s.stayInDrawing);
  const setMagnet = useDrawingStore((s) => s.setMagnet);
  const toggle = useDrawingStore((s) => s.toggle);
  const favourites = useIndicatorPicks((s) => s.favourites);
  const indicators = useMyDefaults((s) => s.indicators);
  const drawings = useMyDefaults((s) => s.drawings);
  const specs = useIndicatorList().data ?? [];
  const byId = new Map(specs.map((s) => [s.id, s]));
  const mine = Object.entries(indicators).flatMap(([id, d]) => {
    const spec = byId.get(id);
    return spec === undefined ? [] : [[spec, checked(spec, d)] as const];
  });
  const tools = (Object.keys(drawings) as DrawingType[]).flatMap((type) => {
    const d = drawings[type];
    return d === undefined ? [] : [[type, d] as const];
  });

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.section}>Drawing tools</legend>
        <div className={`${panel.field} ${styles.wide}`}>
          <label htmlFor="tools-magnet" className={panel.label}>
            Magnet
          </label>
          <select
            id="tools-magnet"
            className={panel.control}
            value={magnet}
            onChange={(event) => {
              setMagnet(MAGNETS.find((m) => m.id === event.target.value)?.id ?? 'off');
            }}
          >
            {MAGNETS.map((m) => (
              <option key={m.id} value={m.id}>
                {m.label}
              </option>
            ))}
          </select>
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={stay}
            onChange={() => {
              toggle('stayInDrawing');
            }}
          />
          Stay in drawing mode
        </label>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.section}>Favourite indicators</legend>
        <p className={styles.hint}>
          {favourites.length === 0
            ? 'None yet: star an indicator in Indicators to keep it at the top.'
            : favourites.map((id) => byId.get(id)?.name ?? id).join(', ')}
        </p>
      </fieldset>
      <h3 className={panel.section}>My indicators</h3>
      {mine.length === 0 ? (
        <p className={styles.hint}>
          Nothing saved yet. On an indicator’s settings, set it and click Save as my default: a new
          one opens that way, and the values are listed here.
        </p>
      ) : (
        mine.map(([spec, d]) => <IndicatorEntry key={spec.id} spec={spec} mine={d} />)
      )}
      <h3 className={panel.section}>My drawing tools</h3>
      {tools.length === 0 ? (
        <p className={styles.hint}>
          Nothing saved yet. On a drawing’s settings, click Save as my default: new drawings of that
          tool start with its look.
        </p>
      ) : (
        tools.map(([type, d]) => <DrawingEntry key={type} type={type} mine={d} />)
      )}
    </>
  );
}

/** A Delete button that asks first and offers Undo. */
function DeleteMine({
  name,
  forget,
  restore,
}: {
  name: string;
  forget: () => void;
  restore: () => void;
}) {
  const showToast = useUiStore((s) => s.showToast);
  return (
    <Button
      variant="danger"
      aria-label={`Delete my default: ${name}`}
      onClick={() => {
        askFirst({
          title: `Delete my default for ${name}?`,
          message: 'Undo in the next message puts it back.',
          confirmLabel: 'Delete my default',
          run: () => {
            forget();
            showToast(`Deleted my default: ${name}.`, restore);
          },
        });
      }}
    >
      Delete
    </Button>
  );
}

function IndicatorEntry({ spec, mine }: { spec: IndicatorInfo; mine: IndicatorDefault }) {
  const saveIndicator = useMyDefaults((s) => s.saveIndicator);
  const save = (next: IndicatorDefault) => {
    saveIndicator(spec.id, isSet(next) ? next : null);
  };
  const setParam = (name: string, value: ParamValue) => {
    const p = spec.params.find((q) => q.name === name);
    const params = Object.fromEntries(
      Object.entries({ ...mine.params, [name]: value }).filter(
        ([key, v]) => key !== name || p?.default !== v,
      ),
    );
    save({ ...mine, params });
  };
  const setStyle = (name: string, style: OutputStyle) => {
    save({ ...mine, styles: { ...mine.styles, [name]: style } });
  };
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>{spec.name}</legend>
      {spec.params
        .filter((p) => mine.params[p.name] !== undefined)
        .map((p) => {
          const value = mine.params[p.name] ?? p.default;
          const id = `mine-${spec.id}-${p.name}`;
          if (p.type === 'int' || p.type === 'float') {
            return (
              <NumberField
                key={p.name}
                label={`${spec.name} ${p.label}`}
                text={p.label}
                value={Number(value)}
                min={p.min ?? undefined}
                max={p.max ?? Number.MAX_SAFE_INTEGER}
                step={p.step ?? (p.type === 'int' ? 1 : 0.1)}
                inline
                onCommit={(v) => {
                  setParam(p.name, p.type === 'int' ? Math.round(v) : v);
                }}
              />
            );
          }
          if (p.type === 'bool') {
            return (
              <label key={p.name} className={panel.check}>
                <input
                  type="checkbox"
                  checked={value === true}
                  onChange={(event) => {
                    setParam(p.name, event.target.checked);
                  }}
                />
                {p.label}
              </label>
            );
          }
          return (
            <div key={p.name} className={`${panel.field} ${styles.wide}`}>
              <label htmlFor={id} className={panel.label}>
                {p.label}
              </label>
              <select
                id={id}
                className={panel.control}
                value={String(value)}
                onChange={(event) => {
                  setParam(p.name, event.target.value);
                }}
              >
                {p.options.map((option) => (
                  <option key={option} value={option}>
                    {optionLabel(p, option)}
                  </option>
                ))}
              </select>
            </div>
          );
        })}
      {spec.outputs
        .filter((o) => mine.styles[o.name] !== undefined)
        .map((o) => {
          const s = mine.styles[o.name] ?? { color: o.color, lineWidth: o.lineWidth };
          return (
            <div key={o.name} className={panel.styleRow}>
              <span className={panel.label}>{o.label}</span>
              <input
                type="color"
                className={panel.color}
                aria-label={`${spec.name} ${o.label} color`}
                value={s.color}
                onChange={(event) => {
                  setStyle(o.name, { ...s, color: event.target.value });
                }}
              />
              <select
                className={panel.control}
                aria-label={`${spec.name} ${o.label} width`}
                value={s.lineWidth}
                onChange={(event) => {
                  setStyle(o.name, { ...s, lineWidth: Number(event.target.value) });
                }}
              >
                {LINE_WIDTHS.map((w) => (
                  <option key={w} value={w}>
                    {w}px
                  </option>
                ))}
              </select>
              {s.lineStyle !== undefined && (
                <span className={styles.hint}>{DASHES[s.lineStyle]}</span>
              )}
              {s.visible === false && <span className={styles.hint}>Hidden</span>}
            </div>
          );
        })}
      <DeleteMine
        name={spec.name}
        forget={() => {
          saveIndicator(spec.id, null);
        }}
        restore={() => {
          saveIndicator(spec.id, mine);
        }}
      />
    </fieldset>
  );
}

function DrawingEntry({ type, mine }: { type: DrawingType; mine: DrawingDefault }) {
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
                {DASHES[l]}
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
      <DeleteMine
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
