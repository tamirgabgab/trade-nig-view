import { useAccountFactors } from '../api/relations.ts';
import { FactorExposureCard } from './FactorExposureCard.tsx';

/** A paper account's factor exposure (its equity in dollars). */
export function AccountFactors({ account }: { account: string }) {
  return <FactorExposureCard query={useAccountFactors(account)} />;
}
