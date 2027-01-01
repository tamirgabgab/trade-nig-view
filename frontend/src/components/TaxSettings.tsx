import { PLANNER_RANGES } from '../store/plannerSettings.ts';
import {
  ADVANCE_LOSSES,
  BANK_YEARS,
  BOUGHT_BACK,
  FIRST_INCOME_YEAR,
  INCOME_RANGE,
  incomeYear,
  PORTFOLIO_RANGES,
  TAX_BASES,
} from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import {
  boughtBack,
  LOSS_MODES,
  LOSS_NAMES,
  lossMode,
  type LossMode,
  type LossRules,
} from '../store/taxSettings.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SegmentedControl } from './SegmentedControl.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';
import { useNow } from './useNow.ts';
import { WaitFields } from './WaitFields.tsx';

const RATES = [
  ['gains_tax_pct', 'Gains tax'],
  ['dividend_tax_pct', 'Dividend tax'],
] as const;

/** On cash, in the real portfolio only (RM11). */
const INTEREST = [
  ['interest_usd_tax_pct', 'Interest tax, dollars'],
  ['interest_ils_tax_pct', 'Interest tax, shekels'],
] as const;

const RULES: readonly (readonly [keyof LossRules, string])[] = [
  ['set_off', 'Set losses against gains'],
  ['foreign_first', 'Losses from abroad go first against income from abroad'],
  ['dividends', 'Set losses against dividends too'],
  ['funds', 'Also against what Israeli funds paid out'],
  ['carry', 'Carry the rest to later years'],
  ['pro_rata_credit', 'Credit foreign tax only on the part of a dividend the losses left'],
];

const HINTS: Record<LossMode, string> = {
  strict:
    'Strict: losses count against the same year’s gains only. Turn off “Set losses against ' +
    'gains” and no loss counts at all.',
  law:
    'By the law: Income Tax Circular 10/2025. A loss from abroad is spent first on gains and ' +
    'dividends from abroad, what an Israeli fund paid out takes no loss, and the rest is carried.',
  lenient:
    'Lenient: the year’s losses are one pool, set against every gain and dividend, as ChartLab ' +
    'counted before. It can show less tax than the law.',
  custom: 'Custom: your own mix of the rules below.',
};

/**
 * Settings › Tax (RM0, ADR 0216): every tax choice in one place. The two rates a new plan and the
 * real portfolio use, the rates of interest on cash (RM11), how a sale's gain is counted, the
 * income of each year the surtax needs (RM1, TX5), what a tax year does with its losses: strict, by
 * the law or lenient, or each rule on its own, a study fund's gain above its ceiling (ES7), a loss
 * bought back and the year-end list's smallest saving (RM2), what the bank counts a late sale by
 * (TX1), what Now, or wait takes for the later sale (TX3), and the half-year advance's losses and
 * its reminder (RM3).
 */
export function TaxSettings() {
  const planner = useSettingsStore((s) => s.planner);
  const portfolio = useSettingsStore((s) => s.portfolio);
  const set = useSettingsStore((s) => s.set);
  const losses = planner.losses;
  const incomes = portfolio.incomes_ils;
  const next = useNow(60_000).getFullYear() + 1;
  const years = Array.from({ length: next - FIRST_INCOME_YEAR + 1 }, (_, i) => next - i);
  const mode = lossMode(losses);
  const setLosses = (next: LossRules) => {
    set({ planner: { ...planner, losses: next } });
  };
  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Rates</legend>
        <div className={styles.fields}>
          {RATES.map(([key, label]) => (
            <NumberField
              key={key}
              label={`${label} %`}
              text={label}
              unit="%"
              value={planner[key]}
              min={PLANNER_RANGES[key][0]}
              max={PLANNER_RANGES[key][1]}
              step={1}
              onCommit={(v) => {
                set({ planner: { ...planner, [key]: v } });
              }}
            />
          ))}
          {INTEREST.map(([key, label]) => (
            <NumberField
              key={key}
              label={`${label} %`}
              text={label}
              unit="%"
              value={portfolio[key]}
              min={PORTFOLIO_RANGES[key][0]}
              max={PORTFOLIO_RANGES[key][1]}
              step={1}
              onCommit={(v) => {
                set({ portfolio: { ...portfolio, [key]: v } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          The real portfolio uses these. A new Planner plan opens with the first two (a saved plan
          keeps its own). On interest from cash: 25% in dollars, which count as linked, and 15% in
          shekels that are not.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A sale’s gain</legend>
        <SettingChoice
          id="settings-tax-base"
          label="Capital gain"
          value={portfolio.tax_base}
          all={TAX_BASES.map(([id]) => id)}
          names={Object.fromEntries(TAX_BASES)}
          long
          onChange={(tax_base) => {
            set({ portfolio: { ...portfolio, tax_base } });
          }}
        />
        <p className={styles.hint}>
          In the real portfolio. By the law, a shekel holding’s cost is indexed by the CPI and a
          dollar holding’s by the dollar.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Surtax</legend>
        <div className={styles.fields}>
          {years.map((year) => {
            const from = incomeYear(incomes, year);
            return (
              <NumberField
                key={year}
                label={`Income in ${year}`}
                unit="₪"
                kind="money"
                placeholder={from === null ? 'Not counted' : `As in ${from}`}
                value={incomes[year] ?? null}
                min={INCOME_RANGE[0]}
                max={INCOME_RANGE[1]}
                step={10_000}
                onClear={() => {
                  const rest = Object.entries(incomes).filter(([y]) => y !== String(year));
                  set({ portfolio: { ...portfolio, incomes_ils: Object.fromEntries(rest) } });
                }}
                onCommit={(v) => {
                  set({ portfolio: { ...portfolio, incomes_ils: { ...incomes, [year]: v } } });
                }}
              />
            );
          })}
        </div>
        <p className={styles.hint}>
          Your taxable income of each year without the real portfolio: a salary, rent, other capital
          income. With it, the year’s tax and a simulated sale count the surtax: 3% above the yearly
          threshold (₪721,560 from 2024 to 2027), and from 2025 2% more on capital income that is
          itself above it. An empty year takes the last one typed before it; 0 is a year with no
          other income. Next year’s moves Portfolio › Income &amp; tax › Now, or wait alone until
          the year begins, and only once this year has an income.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A year’s losses</legend>
        <SegmentedControl<LossMode>
          label="Loss rules"
          options={(['strict', 'law', 'lenient'] as const).map((value) => ({
            value,
            label: LOSS_NAMES[value],
          }))}
          value={mode}
          onChange={(next) => {
            if (next !== 'custom') {
              // The mode decides a loss bought back too, until the user picks again.
              set({
                planner: { ...planner, losses: LOSS_MODES[next] },
                portfolio: { ...portfolio, bought_back: null },
              });
            }
          }}
        />
        <p className={styles.hint}>{HINTS[mode]}</p>
        {RULES.map(([key, label]) => (
          <label key={key} className={panel.check}>
            <input
              type="checkbox"
              checked={losses[key]}
              disabled={
                (key !== 'set_off' && !losses.set_off) ||
                ((key === 'funds' || key === 'pro_rata_credit') && !losses.dividends)
              }
              onChange={(event) => {
                setLosses({ ...losses, [key]: event.target.checked });
              }}
            />
            {label}
          </label>
        ))}
        <p className={styles.hint}>
          Unticked, all the tax withheld abroad on a year’s dividends counts against Israel’s tax on
          what the losses left of them, and what is above it is shown as left for later years.
          Ticked is stricter: the foreign tax on the part a loss took is not counted, now or later.
        </p>
        <p className={styles.hint}>
          Portfolio › Income &amp; tax counts by these at once, and the Planner in its next run: a
          plan taxed every year, and Withdraw. Without “Set losses against gains”, the rebalancing
          plan’s tax counts no loss either. An estimate, not tax advice.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A study fund above its ceiling</legend>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={planner.study_nominal}
            onChange={(event) => {
              set({ planner: { ...planner, study_nominal: event.target.checked } });
            }}
          />
          Tax a study fund’s nominal gain above its ceiling, not the real one
        </label>
        <p className={styles.hint}>
          Unticked, by section 3(e4)(1) of the Ordinance: 25% on the gain above prices. Ticked is
          stricter, as ChartLab counted before 26 December 2026. The Planner’s next run uses it.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A loss bought back</legend>
        <SettingChoice
          id="settings-bought-back"
          label="A loss whose symbol was bought again near the sale"
          value={boughtBack(portfolio, losses)}
          all={BOUGHT_BACK.map(([id]) => id)}
          names={Object.fromEntries(BOUGHT_BACK)}
          long
          onChange={(bought_back) => {
            set({ portfolio: { ...portfolio, bought_back } });
          }}
        />
        <div className={styles.fields}>
          <NumberField
            label="Near: days before or after the sale"
            value={portfolio.bought_back_days}
            min={PORTFOLIO_RANGES.bought_back_days[0]}
            max={PORTFOLIO_RANGES.bought_back_days[1]}
            step={1}
            onCommit={(days) => {
              set({ portfolio: { ...portfolio, bought_back_days: Math.round(days) } });
            }}
          />
        </div>
        <p className={styles.hint}>
          In the real portfolio, over all your accounts; not in the Planner. Strict, By the law and
          Lenient set it too: not counted, counted and marked, counted. No official text names a
          number of days: the assessing officer looks at why the sale was made, so the days are your
          own caution and not a rule that makes a loss safe.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A sale of the year’s last days</legend>
        <SettingChoice
          id="settings-bank-year"
          label="Your bank counts a sale by"
          value={portfolio.bank_year}
          all={BANK_YEARS.map(([id]) => id)}
          names={Object.fromEntries(BANK_YEARS)}
          long
          onChange={(bank_year) => {
            set({ portfolio: { ...portfolio, bank_year } });
          }}
        />
        <p className={styles.hint}>
          A sale on the last trading day settles in January, and no official text was found on which
          of the two days puts it in its year: ask your bank. The answer changes the last day shown
          and its warnings, never an amount: ChartLab counts a sale in the year of its trade.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Year-end list</legend>
        <div className={styles.fields}>
          <NumberField
            label="Smallest saving listed"
            unit="₪"
            kind="money"
            value={portfolio.min_saving_ils}
            min={PORTFOLIO_RANGES.min_saving_ils[0]}
            max={PORTFOLIO_RANGES.min_saving_ils[1]}
            step={50}
            onCommit={(min_saving_ils) => {
              set({ portfolio: { ...portfolio, min_saving_ils } });
            }}
          />
        </div>
        <p className={styles.hint}>
          Portfolio › Income &amp; tax lists a holding at a loss when selling it saves at least this
          much tax, and more than its fee. Now, or wait lists a holding that waiting changes by it.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Now, or wait</legend>
        <div className={styles.fields}>
          <NumberField
            label="Longest wait shown, in days"
            value={portfolio.max_wait_days}
            min={PORTFOLIO_RANGES.max_wait_days[0]}
            max={PORTFOLIO_RANGES.max_wait_days[1]}
            step={1}
            onCommit={(days) => {
              set({ portfolio: { ...portfolio, max_wait_days: Math.round(days) } });
            }}
          />
          <WaitFields advance />
        </div>
        <p className={styles.hint}>
          For Portfolio › Income &amp; tax › Now, or wait alone: no other amount moves with them,
          nor with next year’s income above. The rate is what the money of an advance put off half a
          year earns; empty, the Bank of Israel’s last one. The inflation raises a shekel holding’s
          cost until the later sale; 0: today’s index.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Half-year report</legend>
        <SettingChoice
          id="settings-advance-losses"
          label="Losses the half-year advance counts"
          value={portfolio.advance_losses}
          all={ADVANCE_LOSSES.map(([id]) => id)}
          names={Object.fromEntries(ADVANCE_LOSSES)}
          long
          onChange={(advance_losses) => {
            set({ portfolio: { ...portfolio, advance_losses } });
          }}
        />
        <div className={styles.fields}>
          <NumberField
            label="Remind in Today: days before the report"
            value={portfolio.advance_remind_days}
            min={PORTFOLIO_RANGES.advance_remind_days[0]}
            max={PORTFOLIO_RANGES.advance_remind_days[1]}
            step={1}
            onCommit={(days) => {
              set({ portfolio: { ...portfolio, advance_remind_days: Math.round(days) } });
            }}
          />
        </div>
        <p className={styles.hint}>
          For sales in accounts with no Israeli tax withheld (Fees &amp; tax, each account’s own).
          By the guidance, a loss of an account whose bank sets losses off itself counts only with
          the assessing officer’s approval: Lenient takes it as given, and a loss your rules above
          do not count is not counted here either. 0 days: no reminder.
        </p>
      </fieldset>
    </>
  );
}
