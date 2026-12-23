import { useLedgerEmployer } from '../api/ledger.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useTaxKey } from './useTaxKey.ts';

/** The employer's shares (RM10), asked again when a setting their tax reads changes. */
export function useEmployer() {
  const { espp, points, insurance } = useSettingsStore((s) => s.equity);
  return useLedgerEmployer([
    ...useTaxKey(),
    espp.track,
    espp.period_start,
    espp.offering_months,
    points,
    insurance,
  ]);
}
