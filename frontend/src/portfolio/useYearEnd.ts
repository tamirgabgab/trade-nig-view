import { useLedgerYearEnd, type LedgerHoldingKey } from '../api/ledger.ts';
import { useNow } from '../components/useNow.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useTaxKey } from './useTaxKey.ts';

/** The year-end list with the lines of `leftOut` not in the joint saving (RM2). It is asked again
 *  when the day turns: a page left open overnight would count the days of yesterday. */
export function useYearEnd(leftOut: LedgerHoldingKey[] = [], enabled = true) {
  const least = useSettingsStore((s) => s.portfolio.min_saving_ils);
  const today = useNow(60_000).toDateString();
  return useLedgerYearEnd(leftOut, [...useTaxKey(), least, today], enabled);
}
