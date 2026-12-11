import type { Schemas } from '../api/client.ts';
import { NumberField } from '../components/NumberField.tsx';
import styles from './Agents.module.css';

export type Weighting = Schemas['PortfolioIn']['weighting'];

const WEIGHTINGS: readonly [Weighting, string][] = [
  ['equal', 'Equal: a share each'],
  ['fixed', 'Fixed: a weight a model'],
  ['risk_parity', 'Risk parity: by volatility'],
  ['erc', 'Equal risk (ERC): each adds the same risk'],
  ['hrp', 'Hierarchical (HRP): by clusters of correlation'],
  ['capped', 'Capped minimum variance: long-only, 25% at most each'],
];

/**
 * How the capital splits over the models (AG4, ADR 0094): equally over every symbol, a fixed %
 * a model (split over its symbols), or risk parity (the target volatility over n·σ, σ each
 * symbol's forecast). QB2a (ADR 0143): equal risk contribution or hierarchical risk parity, from
 * the covariance of the symbols' last year of daily returns before each entry, summing to 1.
 * QB2b (ADR 0145): the long-only minimum variance with each symbol at most 25% (raised to 1/N).
 */
export function WeightingFields({
  name,
  weighting,
  target,
  onWeighting,
  onTarget,
}: {
  /** The radios' group name: unique on the page. */
  name: string;
  weighting: Weighting;
  target: number;
  onWeighting: (w: Weighting) => void;
  onTarget: (pct: number) => void;
}) {
  return (
    <fieldset className={styles.formField}>
      <legend>Weights</legend>
      {WEIGHTINGS.map(([id, label]) => (
        <label key={id}>
          <input
            type="radio"
            name={name}
            checked={weighting === id}
            onChange={() => {
              onWeighting(id);
            }}
          />{' '}
          {label}
        </label>
      ))}
      {weighting === 'risk_parity' && (
        <NumberField
          label="Target volatility %"
          text="Target volatility"
          unit="%"
          value={target}
          above={0}
          max={100}
          step={1}
          onCommit={onTarget}
        />
      )}
    </fieldset>
  );
}
