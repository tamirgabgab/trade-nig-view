import { Dices } from 'lucide-react';

import { SCENARIOS, type LabInterval, type LabSource, type Scenario } from '../../api/lab.ts';
import { useSymbols } from '../../api/market.ts';
import { SegmentedControl } from '../SegmentedControl.tsx';
import styles from './Lab.module.css';

const INTERVALS: [LabInterval, string][] = [
  ['1D', 'D'],
  ['1h', '1h'],
];

/** Where a lab's bars come from: a synthetic scenario (with a new-sample button) or a real symbol. */
export function SourcePicker({
  source,
  onChange,
}: {
  source: LabSource;
  onChange: (source: LabSource) => void;
}) {
  const symbols = useSymbols().data ?? [];

  return (
    <div className={styles.source} role="group" aria-label="Data">
      <SegmentedControl
        label="Source"
        options={[
          { value: 'synthetic', label: 'Random stock' },
          { value: 'symbol', label: 'Real symbol' },
        ]}
        value={source.kind}
        onChange={(kind) => {
          onChange(
            kind === 'synthetic'
              ? {
                  kind,
                  scenario: 'random_walk',
                  seed: 1,
                  bars: source.bars,
                  interval: source.interval,
                }
              : {
                  kind,
                  symbol: symbols[0]?.symbol ?? 'AAPL',
                  bars: source.bars,
                  interval: source.interval,
                },
          );
        }}
      />
      <SegmentedControl
        label="Interval"
        options={INTERVALS.map(([value, label]) => ({
          value,
          label,
          title: value === '1h' ? 'Hourly bars, seven per session' : 'Daily bars',
        }))}
        value={source.interval}
        onChange={(interval) => {
          onChange({ ...source, interval });
        }}
      />
      {source.kind === 'synthetic' ? (
        <>
          <select
            className={styles.select}
            aria-label="Scenario"
            value={source.scenario}
            title={SCENARIOS.find((s) => s.id === source.scenario)?.hint}
            onChange={(event) => {
              onChange({ ...source, scenario: event.target.value as Scenario });
            }}
          >
            {SCENARIOS.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            className={styles.iconButton}
            aria-label="New random sample"
            title="New random sample (another seed)"
            onClick={() => {
              onChange({ ...source, seed: source.seed + 1 });
            }}
          >
            <Dices size={16} aria-hidden="true" />
          </button>
        </>
      ) : (
        <select
          className={styles.select}
          aria-label="Symbol"
          value={source.symbol}
          onChange={(event) => {
            onChange({ ...source, symbol: event.target.value });
          }}
        >
          {symbols.map((s) => (
            <option key={s.symbol} value={s.symbol}>
              {s.display} · {s.name}
            </option>
          ))}
        </select>
      )}
    </div>
  );
}
