import { optionLabel, type IndicatorInfo, type ParamValue } from '../api/indicators.ts';
import { LINE_WIDTHS, type OutputStyle } from '../store/indicatorStore.ts';
import { useMyDefaults, type IndicatorDefault } from '../store/myDefaultsStore.ts';
import { ExpressionParam } from './ExpressionParam.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { MyDefaultDelete } from './MyDefaultDelete.tsx';
import { DASH_LABELS, isSet } from './myIndicatorDefaults.ts';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';
import { TimeParamField } from './TimeParamField.tsx';

/** One indicator's my default in Settings › Indicators & drawings (DEF10): its inputs and lines
 *  that differ from the registry, to change within the spec's limits, or delete. */
export function MyIndicatorEntry({ spec, mine }: { spec: IndicatorInfo; mine: IndicatorDefault }) {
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
          if (p.type === 'time') {
            return (
              <div key={p.name} className={`${panel.field} ${styles.wide}`}>
                <label htmlFor={id} className={panel.label}>
                  {p.label}
                </label>
                <TimeParamField
                  id={id}
                  label={`${spec.name} ${p.label}`}
                  className={panel.control}
                  value={Number(value)}
                  onChange={(seconds) => {
                    setParam(p.name, seconds);
                  }}
                />
              </div>
            );
          }
          if (p.type === 'text') {
            return (
              <ExpressionParam
                key={p.name}
                label={`${spec.name} ${p.label}`}
                value={String(value)}
                interval="1m" // a default for every chart: `hour` is allowed, a daily chart refuses it
                reads={null}
                onCommit={(text) => {
                  setParam(p.name, text);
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
                <span className={styles.hint}>{DASH_LABELS[s.lineStyle]}</span>
              )}
              {s.visible === false && <span className={styles.hint}>Hidden</span>}
            </div>
          );
        })}
      <MyDefaultDelete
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
