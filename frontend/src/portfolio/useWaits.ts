import { useLedgerWait, type LedgerHoldingKey } from '../api/ledger.ts';
import { useNow } from '../components/useNow.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useTaxKey } from './useTaxKey.ts';

/** Now, or wait (TX3) for every holding, or for `units` of one (null: all of it). Asked again when
 *  the day turns: every wait is counted from today. */
export function useWaits(holding: LedgerHoldingKey | null = null, units: number | null = null) {
  const own = useSettingsStore((s) => s.portfolio);
  const today = useNow(60_000).toDateString();
  return useLedgerWait({ holding, units }, [
    ...useTaxKey(),
    own.min_saving_ils,
    own.max_wait_days,
    own.next_income_ils,
    own.wait_rate_pct,
    own.wait_inflation_pct,
    own.advance_losses,
    today,
  ]);
}
