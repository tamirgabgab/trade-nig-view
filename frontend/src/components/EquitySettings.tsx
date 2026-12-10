import { useState } from 'react';

import { SWEEP_METRICS } from '../api/equitySweep.ts';
import { MONTHS } from '../planner/equityPlan.ts';
import {
  EVERY,
  GRANT_IN,
  LEFTOVER,
  METHOD_NAMES,
  MODE_NAMES,
  PERIOD,
  RSU_SALES,
  TRACK,
} from '../planner/equityNames.ts';
import {
  ABOVE,
  EQUITY_CHOICES,
  EQUITY_RANGES,
  EQUITY_SETTINGS_DEFAULTS,
  EQUITY_WHOLE,
} from '../store/equitySettings.ts';
import { getPath, setPath } from '../store/plannerFollow.ts';
import { SALE_NAMES } from '../store/equityStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';
import { UNIT_LABELS } from './useEquityCompareChart.ts';

/** A choice's names, from a form's [value, name] pairs. */
const named = (pairs: readonly (readonly [string | number, string])[]): Record<string, string> =>
  Object.fromEntries(pairs.map(([v, name]) => [String(v), name]));
const strings = (path: string) => (EQUITY_CHOICES[path] ?? []).map(String);
/** The two rates the backend keeps below 100 %: the field stops one step short. */
const SHORT_OF: Readonly<Record<string, number>> = {
  'compare.capital_rate_pct': 99,
  'compare.marginal_rate_pct': 99,
};

/**
 * Settings › Equity (DEF9, ADR 0137): a new Equity plan's terms, start and Worlds, the assumed
 * CPI after the known tax years, the Market plan's Equity sales, a chart's first Equity compare
 * panel and the display's choices. The Equity tab follows these until a value is typed there; a
 * plan already set and a chart's panel keep their own, and each run returns the values it used.
 */
export function EquitySettings() {
  const e = useSettingsStore((s) => s.equity);
  const setAll = useSettingsStore((s) => s.set);
  const put = (path: string, v: unknown) => {
    setAll({ equity: setPath(e, path, v) });
  };
  const number = (path: string, label: string, step: number, unit?: string, text?: string) => {
    const [lo, hi] = EQUITY_RANGES[path] ?? [0, 0];
    const whole = EQUITY_WHOLE.includes(path);
    return (
      <NumberField
        label={label}
        text={text ?? label}
        unit={unit}
        kind={whole ? 'count' : undefined}
        value={getPath(e, path) as number}
        min={ABOVE.includes(path) ? undefined : lo}
        above={ABOVE.includes(path) ? lo : undefined}
        max={SHORT_OF[path] ?? hi}
        step={step}
        onCommit={(v) => {
          put(path, whole ? Math.round(v) : v);
        }}
      />
    );
  };
  const choice = (path: string, label: string, names: Record<string, string>, long = false) => (
    <SettingChoice
      id={`settings-equity-${path.replace(/[._]/g, '-')}`}
      label={label}
      value={String(getPath(e, path))}
      all={strings(path)}
      names={names}
      long={long}
      onChange={(v) => {
        // A number's choice (vest every) is stored as the number.
        put(path, typeof getPath(e, path) === 'number' ? Number(v) : v);
      }}
    />
  );
  const check = (path: string, label: string) => (
    <label className={panel.check}>
      <input
        type="checkbox"
        checked={getPath(e, path) === true}
        onChange={(event) => {
          put(path, event.target.checked);
        }}
      />
      {label}
    </label>
  );

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>A new plan</legend>
        <div className={styles.fields}>
          {number('growth_pct', 'Salary growth % a year', 0.1, '%', 'Salary growth')}
          {number('points', 'Credit points', 0.25)}
          {number('start_years_back', 'Start, years back', 1)}
          <IndexField
            value={e.index_symbol}
            onCommit={(v) => {
              put('index_symbol', v);
            }}
          />
        </div>
        {choice('start_month', 'Start month', named(MONTHS))}
        {check('insurance', 'National Insurance and health on the work income')}
        <p className={styles.hint}>
          The Equity tab’s fields follow these until a value is typed there; Reset inputs puts them
          back. The stocks, the salary and the savings are each plan’s own.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>ESPP</legend>
        <div className={styles.fields}>
          {number('espp.contribution_pct', 'ESPP contribution %', 1, '%', 'Contribution')}
          {number('espp.discount_pct', 'ESPP discount %', 1, '%', 'Discount')}
          {number('espp.offering_months', 'Offering, months', 1)}
          {number('espp.hold_years', 'ESPP hold, years', 1, undefined, 'Hold, years')}
        </div>
        {check('espp.limit', 'The $25,000 a year limit')}
        {choice('espp.leftover', 'Leftover', named(LEFTOVER), true)}
        {choice('espp.track', 'Track', named(TRACK), true)}
        {choice('espp.period_start', 'The 24 months start at', named(PERIOD), true)}
        {choice('espp.sale', 'ESPP sale', named(SALE_NAMES), true)}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>RSU</legend>
        <div className={styles.fields}>
          {number('rsu.grant', 'Grant', 100)}
          {number('rsu.grants', 'Grants', 1)}
          {number('rsu.vest_years', 'Vest, years', 1)}
          {number('rsu.cliff_months', 'Cliff, months', 1)}
          {number('rsu.hold_years', 'RSU hold, years', 1, undefined, 'Hold, years')}
        </div>
        {choice('rsu.grant_in', 'Grant in', named(GRANT_IN), true)}
        {choice('rsu.vest_every', 'Vests', named(EVERY))}
        {choice('rsu.sale', 'RSU sale', named(RSU_SALES), true)}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Worlds</legend>
        {choice('worlds.mode', 'Worlds from', named(MODE_NAMES), true)}
        {choice('worlds.method', 'Drawn months', named(METHOD_NAMES), true)}
        <div className={styles.fields}>
          {number('worlds.runs', 'Equity worlds', 100)}
          {number('worlds.seed', 'Equity seed', 1)}
          {number('worlds.block_months', 'Equity block, months', 1)}
          {number('worlds.years', 'Years from the start', 1)}
          {number('worlds.mean_pct', 'Stock mean % a year', 0.5, '%', 'Stock mean')}
          {number('worlds.sd_pct', 'Stock volatility % a year', 1, '%', 'Stock volatility')}
        </div>
        {check('worlds.estimate', 'Estimate the stock from its history (not the two above)')}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Tax and Market</legend>
        <div className={styles.fields}>
          {number('assumed_cpi_pct', 'Assumed CPI % a year', 0.1, '%', 'Assumed CPI')}
        </div>
        <p className={styles.hint}>
          After the known tax years, National Insurance’s limits and the tax amounts move by this
          CPI in a new run of a plan and in the year’s tax; the Worlds keep each world’s own.
        </p>
        {check('add_to_market', 'A new Market plan adds the Equity sales')}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>The chart’s Equity compare</legend>
        <div className={styles.fields}>
          {number('compare.discount_pct', 'Compare discount %', 1, '%', 'Discount')}
          {number('compare.lookback_months', 'Lookback, months', 1)}
          {number('compare.capital_rate_pct', 'Capital rate %', 1, '%', 'Capital rate')}
          {number('compare.marginal_rate_pct', 'Marginal rate %', 1, '%', 'Marginal rate')}
          {number('compare.amount', 'Amount', 100)}
        </div>
        {choice('compare.start', 'Compare 24 months start at', named(PERIOD), true)}
        {choice('compare.unit', 'Unit', UNIT_LABELS)}
        {check('compare.net', 'Net of tax')}
        <div className={styles.fields}>
          {number('sweep.months_back', 'Sweep months back', 1)}
          {number('sweep.step', 'Sweep step, trading days', 1, undefined, 'Sweep step')}
          {number('sweep.holding_months', 'Sweep holding, months', 1)}
        </div>
        {choice(
          'sweep.metric',
          'Sweep metric',
          Object.fromEntries(Object.entries(SWEEP_METRICS).map(([k, m]) => [k, m.label])),
          true,
        )}
        <p className={styles.hint}>
          A chart’s panel opens with these the first time; a chart that opened one, and a saved
          layout, keep their own.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Display</legend>
        <div className={styles.fields}>
          {e.concentration_pct !== null &&
            number('concentration_pct', 'Concentration line %', 1, '%', 'Concentration line')}
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={e.concentration_pct !== null}
            onChange={(event) => {
              put(
                'concentration_pct',
                event.target.checked ? EQUITY_SETTINGS_DEFAULTS.concentration_pct : null,
              );
            }}
          />
          Show the concentration line
        </label>
        {choice('values', 'Worlds values first', { real: 'Real', nominal: 'Nominal' })}
        {choice('open_view', 'Equity opens on', {
          espp: 'ESPP',
          rsu: 'RSU',
          together: 'Together',
          worlds: 'Worlds',
          last: 'The last one shown',
        })}
      </fieldset>
    </>
  );
}

/** The compared index: a symbol, 1 to 20 characters, applied when the field is left. */
function IndexField({ value, onCommit }: { value: string; onCommit: (v: string) => void }) {
  const [text, setText] = useState(value);
  const [shown, setShown] = useState(value);
  if (shown !== value) {
    setShown(value);
    setText(value);
  }
  return (
    <div className={panel.field}>
      <label htmlFor="settings-equity-index" className={panel.label}>
        Compared index
      </label>
      <input
        id="settings-equity-index"
        className={panel.control}
        value={text}
        maxLength={20}
        onChange={(event) => {
          setText(event.target.value.toUpperCase());
        }}
        onBlur={() => {
          const v = text.trim();
          if (v === '') setText(value);
          else onCommit(v);
        }}
      />
    </div>
  );
}
