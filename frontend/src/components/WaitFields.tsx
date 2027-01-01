import { PORTFOLIO_RANGES } from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { NumberField } from './NumberField.tsx';
import { format } from './formatNumber.ts';

/** What a later sale is counted with (TX3), in Settings › Tax and beside Now, or wait: the yearly
 *  rate an advance put off earns (`advance`: there is an account that has one; `published`: the
 *  Bank of Israel's, used while it is empty) and the inflation until then. */
export function WaitFields({
  advance,
  published,
}: {
  advance: boolean;
  published?: number | null | undefined;
}) {
  const portfolio = useSettingsStore((s) => s.portfolio);
  const set = useSettingsStore((s) => s.set);
  return (
    <>
      {advance && (
        <NumberField
          label="Yearly rate for an advance put off"
          unit="%"
          placeholder={published == null ? undefined : format(published, 'number')}
          value={portfolio.wait_rate_pct}
          min={PORTFOLIO_RANGES.wait_rate_pct[0]}
          max={PORTFOLIO_RANGES.wait_rate_pct[1]}
          step={0.25}
          onClear={() => {
            set({ portfolio: { ...portfolio, wait_rate_pct: null } });
          }}
          onCommit={(wait_rate_pct) => {
            set({ portfolio: { ...portfolio, wait_rate_pct } });
          }}
        />
      )}
      <NumberField
        label="Yearly inflation until a later sale"
        unit="%"
        value={portfolio.wait_inflation_pct}
        min={PORTFOLIO_RANGES.wait_inflation_pct[0]}
        max={PORTFOLIO_RANGES.wait_inflation_pct[1]}
        step={0.5}
        onCommit={(wait_inflation_pct) => {
          set({ portfolio: { ...portfolio, wait_inflation_pct } });
        }}
      />
    </>
  );
}
