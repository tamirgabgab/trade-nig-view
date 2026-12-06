import { useSettingsStore } from '../store/settingsStore.ts';
import {
  DOLLARS,
  format,
  PLACES,
  SHEKELS,
  type CurrencySettings as Currency,
} from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const PLACE_NAMES: Record<Currency['place'], string> = {
  before: 'Before the number (₪1,234.00)',
  after: 'After the number (1,234.00 ₪)',
};

/** Settings › Currency (DEF2, ADR 0121): how the shekel and the dollar are written, and where. */
export function CurrencySettings() {
  const settings = useSettingsStore();
  const c = settings.currency;
  const set = (patch: Partial<Currency>) => {
    settings.set({ currency: { ...c, ...patch } });
  };

  return (
    <>
      <table className={styles.numbers} aria-label="Currency preview">
        <caption className={panel.label}>Preview</caption>
        <tbody>
          {(['₪', '$'] as const).map((sign) => (
            <tr key={sign}>
              <th scope="row">{sign === '₪' ? 'Shekels' : 'Dollars'}</th>
              <td>{format(1234, 'money', { currency: sign })}</td>
              <td>{format(-1234, 'money', { currency: sign })}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <SettingChoice
        id="currency-shekel"
        label="Shekel sign"
        value={c.shekel}
        all={SHEKELS}
        onChange={(shekel) => {
          set({ shekel });
        }}
      />
      <SettingChoice
        id="currency-dollar"
        label="Dollar sign"
        value={c.dollar}
        all={DOLLARS}
        onChange={(dollar) => {
          set({ dollar });
        }}
      />
      <SettingChoice
        id="currency-place"
        label="Sign’s place"
        value={c.place}
        all={PLACES}
        names={PLACE_NAMES}
        onChange={(place) => {
          set({ place });
        }}
      />
    </>
  );
}
