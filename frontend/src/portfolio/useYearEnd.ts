import { useLedgerYearEnd, type LedgerHoldingKey } from '../api/ledger.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useTaxKey } from './useTaxKey.ts';

/** The year-end list with the lines of `leftOut` not in the joint saving (RM2). */
export function useYearEnd(leftOut: LedgerHoldingKey[] = [], enabled = true) {
  const least = useSettingsStore((s) => s.portfolio.min_saving_ils);
  return useLedgerYearEnd(leftOut, [...useTaxKey(), least], enabled);
}
