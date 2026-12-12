import { useEquityFactors } from '../api/relations.ts';
import { FactorExposureCard } from './FactorExposureCard.tsx';

/** A backtest's equity (its last value each day): the strategy's factor exposure. */
export function EquityFactors({
  days,
  equity,
}: {
  days: readonly number[];
  equity: readonly number[];
}) {
  return <FactorExposureCard query={useEquityFactors(days, equity)} />;
}
