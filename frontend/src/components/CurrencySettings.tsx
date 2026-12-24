import { useSettingsStore } from '../store/settingsStore.ts';
import {
  DOLLARS,
  EUROS,
  format,
  HOMES,
  PENCE,
  PLACES,
  POUNDS,
  SHEKELS,
  type CurrencySettings as Currency,
} from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const HOME_NAMES: Record<Currency['home'], string> = {
  ILS: 'Shekels (as kept)',
  USD: 'Dollars (shekel totals converted at the day’s rate)',
};
const PREVIEW = [
  ['₪', 'Shekels'],
  ['$', 'Dollars'],
  ['€', 'Euros'],
  ['£', 'Pounds'],
  [PENCE, 'Pence (London)'],
] as const;

/** The preview's ₪ per $. */
const SAMPLE_RATE = 3.7;

const PLACE_NAMES: Record<Currency['place'], string> = {
  before: 'Before the number (₪1,234.00)',
  after: 'After the number (1,234.00 ₪)',
};

/** Settings › Currency (DEF2, ADR 0121; DEF5, ADR 0129): how each currency is written and
 *  where, and the home currency the plans' and accounts' shekel totals are shown in. */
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
          {PREVIEW.map(([sign, name]) => (
            <tr key={sign}>
              <th scope="row">{name}</th>
              <td>{format(1234, 'money', { currency: sign, yours: false })}</td>
              <td>{format(-1234, 'money', { currency: sign, yours: false })}</td>
            </tr>
          ))}
          <tr>
            <th scope="row">A card’s total</th>
            <td colSpan={2}>
              {format(12345, 'money', {
                currency: '₪',
                rate: SAMPLE_RATE,
                brackets: true,
                yours: false,
              })}
            </td>
          </tr>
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
        id="currency-euro"
        label="Euro sign"
        value={c.euro}
        all={EUROS}
        onChange={(euro) => {
          set({ euro });
        }}
      />
      <SettingChoice
        id="currency-pound"
        label="Pound sign"
        value={c.pound}
        all={POUNDS}
        onChange={(pound) => {
          set({ pound });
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
      <SettingChoice
        id="currency-home"
        label="Home currency"
        value={c.home}
        all={HOMES}
        names={HOME_NAMES}
        onChange={(home) => {
          set({ home });
        }}
      />
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={c.brackets}
          onChange={(event) => {
            set({ brackets: event.target.checked });
          }}
        />
        Totals in both currencies on the summary cards
      </label>
    </>
  );
}
