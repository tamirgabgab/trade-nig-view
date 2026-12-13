import { useStrategyCatalog } from '../api/strategies.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './WatcherDialog.module.css';

export type Side = 'long' | 'short' | 'both';
export interface WatchedStrategy {
  name: string;
  side: Side;
  params: Record<string, number | boolean>;
}

/**
 * A Python file of strategies/ as a watcher's rule (NT3): which file, which entry it fires on, and
 * its parameters (missing ones: the file's defaults). A file with an error, or one of ChartLab's
 * built-in daily rules, is not offered.
 */
export function StrategyWatchFields({
  value,
  onChange,
}: {
  value: WatchedStrategy;
  onChange: (next: WatchedStrategy) => void;
}) {
  const files = (useStrategyCatalog().data?.python ?? []).filter(
    (f) => !f.builtin && f.error === null,
  );
  const file = files.find((f) => f.module === value.name);
  return (
    <>
      <div className={styles.row}>
        <label>
          Strategy file
          <select
            aria-label="Watcher strategy"
            className={panel.control}
            value={value.name}
            onChange={(e) => {
              onChange({ ...value, name: e.target.value, params: {} });
            }}
          >
            {file === undefined && <option value="">Pick a file in strategies/</option>}
            {files.map((f) => (
              <option key={f.module} value={f.module}>
                {f.module}.py
              </option>
            ))}
          </select>
        </label>
        <label>
          Fires on
          <select
            aria-label="Watcher strategy side"
            className={panel.control}
            value={value.side}
            onChange={(e) => {
              onChange({ ...value, side: e.target.value as Side });
            }}
          >
            <option value="long">Its long entry</option>
            <option value="short">Its short entry</option>
            <option value="both">Either entry</option>
          </select>
        </label>
      </div>
      {file !== undefined && file.params.length > 0 && (
        <div className={styles.row}>
          {file.params.map((p) =>
            p.type === 'bool' ? (
              <label key={p.name} className={panel.check}>
                <input
                  type="checkbox"
                  checked={Boolean(value.params[p.name] ?? p.default)}
                  onChange={(e) => {
                    onChange({ ...value, params: { ...value.params, [p.name]: e.target.checked } });
                  }}
                />
                {p.label}
              </label>
            ) : (
              <NumberField
                key={p.name}
                label={p.label}
                value={Number(value.params[p.name] ?? p.default)}
                min={p.min ?? -1e12}
                max={p.max ?? 1e12}
                step={p.type === 'int' ? 1 : 0.1}
                onCommit={(v) => {
                  const n = p.type === 'int' ? Math.round(v) : v;
                  onChange({ ...value, params: { ...value.params, [p.name]: n } });
                }}
              />
            ),
          )}
        </div>
      )}
      {file !== undefined && file.description !== '' && (
        <p className={panel.hint}>{file.description}</p>
      )}
    </>
  );
}
