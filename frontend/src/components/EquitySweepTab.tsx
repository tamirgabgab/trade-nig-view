import { equitySweepBody, type EquityCompare } from '../api/equityCompare.ts';
import {
  RSU_METRICS,
  SWEEP_METRICS,
  SWEEP_PARAMS,
  type SweepAxis,
  type SweepMetric,
  type SweepParam,
  type SweepUnit,
} from '../api/equitySweep.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useEquityStore } from '../store/equityStore.ts';
import { useEquitySweepStore } from '../store/equitySweepStore.ts';
import { Button } from './Button.tsx';
import { DateField } from './DateField.tsx';
import { day } from './equitySweepCase.ts';
import { format } from './formatNumber.ts';
import styles from './ForecastPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SegmentedControl } from './SegmentedControl.tsx';

const UNITS: [SweepUnit, string][] = [
  ['trading', 'Trading days'],
  ['calendar', 'Calendar days'],
  ['months', 'Months'],
];

/**
 * The Equity compare panel's Sweep tab (ES3c): one or two of the purchase day, the holding or the
 * sale day, the marginal rate and the vesting over a range, the panel's other terms fixed, every
 * case on the daily bars in the background. The results open under the chart.
 */
export function EquitySweepTab({ settings: s }: { settings: EquityCompare }) {
  const set = useChartStore((st) => st.setEquityCompare);
  const symbol = useChartStore((st) => st.symbol);
  const adjusted = useChartStore((st) => st.adjusted);
  const espp = useEquityStore((st) => st.espp);
  const rsuStock = useEquityStore((st) => st.rsu);
  const { running, pct, error, result, key, open, run, cancel, show } = useEquitySweepStore();
  const w = s.sweep;
  const setSweep = (changes: Partial<EquityCompare['sweep']>) => {
    set({ sweep: { ...w, ...changes } });
  };
  const body = equitySweepBody(symbol, adjusted, s);
  const fresh = result !== null && JSON.stringify(body) === key;
  const swept = [w.x.param, w.y?.param];
  const rsu = RSU_METRICS.includes(w.metric);
  // The employer's two stocks differ (ES2): either can be swept instead of the chart's.
  const others = espp !== null && rsuStock !== null && espp !== rsuStock ? [espp, rsuStock] : [];

  const axis = (
    a: SweepAxis,
    name: string,
    onChange: (a: SweepAxis) => void,
    other?: SweepParam,
  ) => {
    const kind = SWEEP_PARAMS[a.param].kind;
    const rate = kind === 'rate' ? 100 : 1;
    const bound = (end: 'start' | 'stop', label: string) => {
      const v = a[end];
      if (kind === 'date') {
        return (
          <DateField
            label={`${name} ${label.toLowerCase()}`}
            value={v === null ? '' : day(v)}
            optional
            onChange={(value) => {
              onChange({ ...a, [end]: value === '' ? null : barSeconds(value) });
            }}
          />
        );
      }
      const own = SWEEP_PARAMS[a.param].axis[end] ?? 0;
      return (
        <NumberField
          label={`${name} ${label.toLowerCase()}${kind === 'rate' ? ' %' : ''}`}
          text={label}
          unit={kind === 'rate' ? '%' : undefined}
          kind={kind === 'rate' ? undefined : 'count'}
          value={(v ?? own) * rate}
          min={0}
          max={kind === 'rate' ? 99 : 120}
          step={1}
          onCommit={(value) => {
            onChange({ ...a, [end]: kind === 'rate' ? value / 100 : Math.round(value) });
          }}
        />
      );
    };
    return (
      <>
        <label className={styles.field}>
          {name}
          <select
            value={a.param}
            onChange={(event) => {
              onChange(SWEEP_PARAMS[event.target.value as SweepParam].axis);
            }}
          >
            {(Object.keys(SWEEP_PARAMS) as SweepParam[])
              .filter((p) => p !== other)
              .map((p) => (
                <option
                  key={p}
                  value={p}
                  disabled={p === 'vesting' && !rsu}
                  title={
                    p === 'vesting' && !rsu ? 'The vesting moves only the RSU metrics' : undefined
                  }
                >
                  {SWEEP_PARAMS[p].label}
                </option>
              ))}
          </select>
        </label>
        {bound('start', 'From')}
        {bound('stop', 'To')}
        <NumberField
          label={`${name} step${kind === 'rate' ? ' %' : ''}`}
          text="Step"
          unit={kind === 'rate' ? '%' : undefined}
          kind={kind === 'rate' ? undefined : 'count'}
          value={a.step * rate}
          above={0}
          max={kind === 'date' ? 1000 : kind === 'rate' ? 50 : 48}
          step={kind === 'rate' ? 0.5 : 1}
          onCommit={(value) => {
            onChange({ ...a, step: kind === 'rate' ? value / 100 : value });
          }}
        />
        {kind === 'date' && (
          <label className={styles.field}>
            {name} unit
            <select
              value={a.unit}
              onChange={(event) => {
                onChange({ ...a, unit: event.target.value as SweepUnit });
              }}
            >
              {UNITS.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
      </>
    );
  };

  return (
    <>
      <div className={styles.settings}>
        <label className={styles.field}>
          Metric
          <select
            value={w.metric}
            onChange={(event) => {
              setSweep({ metric: event.target.value as SweepMetric });
            }}
          >
            {(Object.keys(SWEEP_METRICS) as SweepMetric[]).map((m) => (
              <option key={m} value={m}>
                {SWEEP_METRICS[m].label}
              </option>
            ))}
          </select>
        </label>
        {others.length > 0 && (
          <label className={styles.field}>
            Stock
            <select
              value={w.symbol ?? ''}
              onChange={(event) => {
                setSweep({ symbol: event.target.value === '' ? null : event.target.value });
              }}
            >
              <option value="">The chart&apos;s ({symbol})</option>
              {others
                .filter((o) => o !== symbol)
                .map((o) => (
                  <option key={o} value={o}>
                    {o === espp ? 'The ESPP stock' : 'The RSU stock'} ({o})
                  </option>
                ))}
            </select>
          </label>
        )}
      </div>
      <div className={styles.settings}>
        {axis(
          w.x,
          'Sweep',
          (x) => {
            setSweep({ x });
          },
          w.y?.param,
        )}
      </div>
      <div className={styles.settings}>
        <label className={styles.field}>
          And
          <select
            value={w.y?.param ?? ''}
            onChange={(event) => {
              const p = event.target.value as SweepParam | '';
              setSweep({ y: p === '' ? null : SWEEP_PARAMS[p].axis });
            }}
          >
            <option value="">Nothing else</option>
            {(Object.keys(SWEEP_PARAMS) as SweepParam[])
              .filter((p) => p !== w.x.param)
              .map((p) => (
                <option key={p} value={p} disabled={p === 'vesting' && !rsu}>
                  {SWEEP_PARAMS[p].label}
                </option>
              ))}
          </select>
        </label>
        {w.y !== null &&
          axis(
            w.y,
            'And',
            (y) => {
              setSweep({ y });
            },
            w.x.param,
          )}
      </div>
      <div className={styles.settings}>
        {!swept.includes('holding') && !swept.includes('sale') && (
          <SegmentedControl
            label="Sell"
            options={[
              { value: 'held', label: 'After months' },
              { value: 'day', label: 'On one day' },
            ]}
            value={w.sale === null ? 'held' : 'day'}
            onChange={(v) => {
              setSweep({ sale: v === 'held' ? null : (s.sale_time ?? s.time ?? null) });
            }}
          />
        )}
        {!swept.includes('holding') && !swept.includes('sale') && w.sale !== null && (
          <DateField
            label="Sale day"
            value={day(w.sale)}
            onChange={(value) => {
              if (value !== '') setSweep({ sale: barSeconds(value) });
            }}
          />
        )}
        {!swept.includes('holding') && !swept.includes('sale') && w.sale === null && (
          <NumberField
            label="Held months"
            kind="count"
            value={w.holding_months}
            min={1}
            max={120}
            step={1}
            onCommit={(v) => {
              setSweep({ holding_months: Math.round(v) });
            }}
          />
        )}
        {!swept.includes('t0') && (
          <p className={styles.note}>
            Purchase day:{' '}
            {s.time === null ? 'pick it on the Compare tab, or sweep it' : day(s.time)}.
          </p>
        )}
      </div>
      <div className={styles.section}>
        {running === null ? (
          <Button
            size="sm"
            onClick={() => {
              void run(body);
            }}
          >
            Run sweep
          </Button>
        ) : (
          <p className={styles.summary} role="status">
            Running the sweep{pct === null ? '…' : `: ${format(pct, 'percent')}`}{' '}
            <Button variant="ghost" size="sm" onClick={cancel}>
              Cancel
            </Button>
          </p>
        )}{' '}
        {result !== null && !open && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              show(true);
            }}
          >
            Show results
          </Button>
        )}
        {result !== null && !fresh && running === null && (
          <p className={styles.note}>The results are from other settings: run the sweep again.</p>
        )}
        {error !== null && (
          <p className={styles.note} role="alert">
            {error}
          </p>
        )}
      </div>
    </>
  );
}
