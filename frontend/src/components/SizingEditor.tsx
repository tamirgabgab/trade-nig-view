import type { Strategy } from '../api/strategies.ts';
import f from './ForecastPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { NumberField } from './NumberField.tsx';

type Sizing = NonNullable<Strategy['sizing']>;
type Kind = Sizing['kind'];

const KINDS: { kind: Kind; label: string; value: string; initial: number; max: number }[] = [
  {
    kind: 'equity',
    label: 'A share of the equity',
    value: '% of the equity',
    initial: 100,
    max: 100,
  },
  { kind: 'units', label: 'Fixed units', value: 'Units', initial: 100, max: 1e9 },
  { kind: 'money', label: 'Fixed money', value: 'Money', initial: 10_000, max: 1e12 },
  {
    kind: 'risk',
    label: 'Fixed risk at the stop',
    value: '% of the equity at risk',
    initial: 1,
    max: 100,
  },
  {
    kind: 'volatility',
    label: 'Volatility target',
    value: 'Target volatility % a year',
    initial: 15,
    max: 1000,
  },
];

/**
 * How much each entry trades (B3, ADR 0046), saved with the strategy: a share of the equity (all
 * of it by default), fixed units or money, the size that loses a % of the equity at the stop
 * (needs a stop), or a volatility target over a forecast (the HAR forecast from the daily bars, or
 * the HAR-RV forecast from the 5m bars, E6); and an optional cap on the position's one-bar 99 % VaR.
 * Never more than the equity.
 */
export function SizingEditor({
  strategy,
  onChange,
}: {
  strategy: Strategy;
  onChange: (strategy: Strategy) => void;
}) {
  const sizing: Sizing = strategy.sizing ?? {
    kind: 'equity',
    value: 100,
    var_cap: null,
    forecast: 'har',
  };
  const kind = KINDS.find((k) => k.kind === sizing.kind) ?? KINDS[0];
  const hasStop = strategy.exits?.stop != null;
  const set = (next: Partial<Sizing>) => {
    onChange({ ...strategy, sizing: { ...sizing, ...next } });
  };
  if (kind === undefined) return null;

  return (
    <div className={f.settings}>
      <label className={f.field}>
        Position size
        <select
          className={f.select}
          value={sizing.kind}
          onChange={(event) => {
            const next = KINDS.find((k) => k.kind === event.target.value);
            // Only a volatility target reads a forecast: another kind goes back to the default.
            if (next !== undefined) set({ kind: next.kind, value: next.initial, forecast: 'har' });
          }}
        >
          {KINDS.map((k) => (
            <option
              key={k.kind}
              value={k.kind}
              disabled={k.kind === 'risk' && !hasStop}
              title={k.kind === 'risk' && !hasStop ? 'Needs a stop' : undefined}
            >
              {k.label}
              {k.kind === 'risk' && !hasStop ? ' (needs a stop)' : ''}
            </option>
          ))}
        </select>
      </label>
      <NumberField
        label={kind.value}
        value={sizing.value}
        min={1e-9}
        max={kind.max}
        step={kind.kind === 'money' ? 1000 : 1}
        onCommit={(value) => {
          set({ value });
        }}
      />
      {sizing.kind === 'volatility' && (
        <label className={f.field}>
          Volatility forecast
          <select
            className={f.select}
            value={sizing.forecast}
            onChange={(event) => {
              set({ forecast: event.target.value === 'har_rv' ? 'har_rv' : 'har' });
            }}
          >
            <option value="har">HAR, from the daily bars</option>
            <option
              value="har_rv"
              title="Daily bars of a US stock or ETF with 5m bars; elsewhere nothing opens and the run says why"
            >
              HAR-RV, from the 5m bars
            </option>
          </select>
        </label>
      )}
      <label className={f.check}>
        <input
          type="checkbox"
          checked={sizing.var_cap != null}
          onChange={(event) => {
            set({ var_cap: event.target.checked ? 2 : null });
          }}
        />
        Cap the one-bar 99% VaR
      </label>
      {sizing.var_cap != null && (
        <NumberField
          label="VaR at most, % of the equity"
          value={sizing.var_cap}
          min={1e-9}
          max={100}
          step={0.5}
          onCommit={(var_cap) => {
            set({ var_cap });
          }}
        />
      )}
      <span className={f.note}>
        <LearnLink target="position-sizing">How to size a trade</LearnLink>
      </span>
    </div>
  );
}
