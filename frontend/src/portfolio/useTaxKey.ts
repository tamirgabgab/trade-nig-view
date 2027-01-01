import { useSettingsStore } from '../store/settingsStore.ts';

/** Settings › Tax as the ledger's tax reads it: in the key of every query it changes. */
export function useTaxKey() {
  const {
    tax_base,
    yearly_income_ils,
    interest_usd_tax_pct,
    interest_ils_tax_pct,
    bought_back,
    bought_back_days,
    bank_year,
  } = useSettingsStore((s) => s.portfolio);
  const { gains_tax_pct, dividend_tax_pct, losses } = useSettingsStore((s) => s.planner);
  return [
    tax_base,
    yearly_income_ils,
    interest_usd_tax_pct,
    interest_ils_tax_pct,
    bought_back,
    bought_back_days,
    bank_year,
    gains_tax_pct,
    dividend_tax_pct,
    losses,
  ];
}
