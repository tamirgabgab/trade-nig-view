import { format } from '../../components/formatNumber.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { useHindsightStore } from '../../store/hindsightStore.ts';
import { useSettingsStore } from '../../store/settingsStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerFold } from '../PlannerFold.tsx';
import { percent, shekels } from '../plannerFormat.ts';
import { PlannerSelect } from '../PlannerSelect.tsx';

const CASH = [
  ['none', 'Nothing, 0%'],
  ['rate', 'A yearly rate'],
  ['boi', 'The Bank of Israel’s rate, as it was'],
] as const;
const HELD_IN = [
  ['fund', 'A money-market fund'],
  ['deposit', 'A bank deposit (15% on its interest)'],
] as const;
const BASES = [
  ['nominal', 'Nominal gain (₪)'],
  ['real', 'Real gain (cost indexed by the CPI)'],
  ['currency', 'Gain in the stock’s currency'],
  ['law', 'By the law (CPI for ₪ stocks, USD/ILS for dollar ones, capped)'],
] as const;
const INDEXES = [
  ['historical', 'Actual CPI (from 1994)'],
  ['assumed', 'An assumed rate'],
] as const;

const months = (n: number) => `${format(n, 'count')} month${n === 1 ? '' : 's'}`;
const pct = (value: number) => percent(value / 100);

/** What opens on demand: the limits, the cash, the costs, the tax and the currency (MX3a). Each
 *  says beside its title what it holds. */
export function HindsightMore() {
  const { limits, cash, costs, taxes, useFx, inflation } = useHindsightStore((s) => s.form);
  const update = useHindsightStore((s) => s.update);
  const settings = useSettingsStore((s) => s.planner);
  const gains = taxes.gains ?? settings.gains_tax_pct;
  const dividend = taxes.dividend ?? settings.dividend_tax_pct;
  const setCosts = (changes: Partial<typeof costs>) => {
    update({ costs: { ...costs, ...changes } });
  };
  const setCash = (changes: Partial<typeof cash>) => {
    update({ cash: { ...cash, ...changes } });
  };
  const held = [
    ...(limits.least > 0 ? [`at least ${months(limits.least)}`] : []),
    ...(limits.most > 0 ? [`at most ${months(limits.most)}`] : []),
  ];
  const others = [
    ...(costs.deposit > 0 ? [`${pct(costs.deposit)} a deposit`] : []),
    ...(costs.management > 0 ? [`${pct(costs.management)} a year`] : []),
    ...(costs.monthly > 0 ? [`${shekels(costs.monthly)} a month`] : []),
    ...(costs.least > 0 ? ['a least commission'] : []),
    ...(costs.conversion > 0 ? [`${pct(costs.conversion)} to convert`] : []),
    ...(costs.whole ? ['whole shares'] : []),
  ];
  return (
    <>
      <PlannerFold
        title="Limits"
        state={held.length === 0 ? 'none' : `held ${held.join(', ')}`}
        initiallyOpen={false}
      >
        <div className={styles.grid}>
          <PlannerField
            label="Hold at least (months)"
            kind="count"
            value={limits.least}
            max={1200}
            onChange={(least) => {
              update({ limits: { ...limits, least } });
            }}
          />
          <PlannerField
            label="Hold at most (months)"
            kind="count"
            value={limits.most}
            max={1200}
            onChange={(most) => {
              update({ limits: { ...limits, most } });
            }}
          />
        </div>
        <p className={styles.note}>0: no limit. The end sells whatever is held.</p>
      </PlannerFold>
      <PlannerFold
        title="Cash"
        state={
          cash.kind === 'none'
            ? 'earns nothing'
            : cash.kind === 'rate'
              ? `${pct(cash.rate)} a year`
              : 'the Bank of Israel’s rate'
        }
        initiallyOpen={false}
      >
        <div className={styles.grid}>
          <PlannerSelect
            className={styles.wide}
            label="Money that waits earns"
            value={cash.kind}
            options={CASH}
            onChange={(kind) => {
              setCash({ kind });
            }}
          />
          {cash.kind === 'rate' && (
            <PlannerField
              label="Cash % a year, before tax"
              unit="%"
              value={cash.rate}
              max={100}
              step={0.1}
              onChange={(rate) => {
                setCash({ rate });
              }}
            />
          )}
          {cash.kind === 'boi' && (
            <PlannerField
              label="Less, % a year"
              unit="%"
              value={cash.spread}
              max={100}
              step={0.1}
              onChange={(spread) => {
                setCash({ spread });
              }}
            />
          )}
          {cash.kind !== 'none' && (
            <>
              <PlannerSelect
                label="Held in"
                value={cash.deposit ? 'deposit' : 'fund'}
                options={HELD_IN}
                onChange={(where) => {
                  setCash({ deposit: where === 'deposit' });
                }}
              />
              <label className={[panel.check, styles.wide].join(' ')}>
                <input
                  type="checkbox"
                  checked={cash.managed}
                  onChange={(event) => {
                    setCash({ managed: event.target.checked });
                  }}
                />
                The management fee is taken from cash too
              </label>
            </>
          )}
        </div>
      </PlannerFold>
      <PlannerFold
        title="Costs"
        state={[`${pct(costs.buy)} to buy, ${pct(costs.sell)} to sell`, ...others].join(', ')}
        initiallyOpen={false}
      >
        <div className={styles.grid}>
          <PlannerField
            label="Buy commission %"
            unit="%"
            value={costs.buy}
            max={50}
            step={0.01}
            onChange={(buy) => {
              setCosts({ buy });
            }}
          />
          <PlannerField
            label="Sell commission %"
            unit="%"
            value={costs.sell}
            max={50}
            step={0.01}
            onChange={(sell) => {
              setCosts({ sell });
            }}
          />
          <PlannerField
            label="Deposit fee %"
            unit="%"
            value={costs.deposit}
            max={50}
            step={0.05}
            onChange={(deposit) => {
              setCosts({ deposit });
            }}
          />
          <PlannerField
            label="Management fee % a year"
            unit="%"
            value={costs.management}
            max={50}
            step={0.05}
            onChange={(management) => {
              setCosts({ management });
            }}
          />
          <PlannerField
            label="Account fee ₪ a month"
            unit="₪"
            kind="money"
            value={costs.monthly}
            max={1e12}
            onChange={(monthly) => {
              setCosts({ monthly });
            }}
          />
          <PlannerField
            label="Least commission a trade, in the stock’s currency"
            kind="money"
            value={costs.least}
            max={1e12}
            onChange={(least) => {
              setCosts({ least });
            }}
          />
          <PlannerField
            label="Currency conversion %"
            unit="%"
            value={costs.conversion}
            max={50}
            step={0.05}
            onChange={(conversion) => {
              setCosts({ conversion });
            }}
          />
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={costs.whole}
              onChange={(event) => {
                setCosts({ whole: event.target.checked });
              }}
            />
            Whole shares only
          </label>
        </div>
      </PlannerFold>
      <PlannerFold
        title="Tax, dollar and CPI"
        state={`${pct(gains)} on gains, ${useFx ? 'with' : 'without'} the dollar`}
        initiallyOpen={false}
      >
        <div className={styles.grid}>
          <PlannerField
            label="Capital gains %"
            unit="%"
            value={gains}
            max={100}
            onChange={(next) => {
              update({ taxes: { ...taxes, gains: next } });
            }}
          />
          <PlannerField
            label="Dividends %"
            unit="%"
            value={dividend}
            max={100}
            onChange={(next) => {
              update({ taxes: { ...taxes, dividend: next } });
            }}
          />
          <PlannerSelect
            className={styles.wide}
            label="Taxed on"
            value={taxes.base}
            options={BASES}
            onChange={(base) => {
              update({ taxes: { ...taxes, base } });
            }}
          />
          <PlannerSelect
            label="Inflation"
            value={inflation.mode}
            options={INDEXES}
            onChange={(mode) => {
              update({ inflation: { ...inflation, mode } });
            }}
          />
          {inflation.mode === 'assumed' && (
            <PlannerField
              label="Inflation % a year"
              unit="%"
              value={inflation.mean}
              min={-20}
              max={100}
              step={0.1}
              onChange={(mean) => {
                update({ inflation: { ...inflation, mean } });
              }}
            />
          )}
          <label className={[panel.check, styles.wide].join(' ')}>
            <input
              type="checkbox"
              checked={useFx}
              onChange={(event) => {
                update({ useFx: event.target.checked });
              }}
            />
            With the dollar’s effect on dollar stocks
          </label>
        </div>
      </PlannerFold>
    </>
  );
}
