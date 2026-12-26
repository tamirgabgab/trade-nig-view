import { useLedgerEmployer } from '../api/ledger.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useTaxKey } from './useTaxKey.ts';

/** The settings the tax of the employer's shares reads (RM10), Settings › Tax's too: in the key of
 *  every query with them. */
export function useEmployerKey() {
  const { espp, points, insurance, linkage } = useSettingsStore((s) => s.equity);
  return [
    ...useTaxKey(),
    espp.track,
    espp.period_start,
    espp.offering_months,
    points,
    insurance,
    linkage,
  ];
}

export const useEmployer = () => useLedgerEmployer(useEmployerKey());
