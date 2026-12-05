import { Crosshair } from 'lucide-react';
import { useState } from 'react';

import {
  EQUITY_BOUNDS,
  EQUITY_COMPARE_DEFAULTS,
  EQUITY_SOURCES,
  type EquityCompare,
  type EquityCompareResult,
  type EquitySource,
} from '../api/equityCompare.ts';
import { useIndicatorList } from '../api/indicators.ts';
import { fetchIncomeTax } from '../api/planner.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useEquityStore, yearSalary } from '../store/equityStore.ts';
import { useEquitySweepStore } from '../store/equitySweepStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import { DateField } from './DateField.tsx';
import { EmptyState } from './EmptyState.tsx';
import { EquitySweepTab } from './EquitySweepTab.tsx';
import { format } from './formatNumber.ts';
import styles from './ForecastPanel.module.css';
import { addIndicator } from './indicatorActions.ts';
import { NumberField } from './NumberField.tsx';
import { SegmentedControl } from './SegmentedControl.tsx';
import { useChartCurrency } from './useChartCurrency.ts';
import { EQUITY_LABELS, UNIT_LABELS, useChartEquityCompare } from './useEquityCompareChart.ts';
import { useWorkspaceStore } from '../store/workspaceStore.ts';

const day = (seconds: number) => new Date(seconds * 1000).toISOString().slice(0, 10);

/**
 * The Equity compare tab (ES3a, ADR 0109): a regular buyer, an ESPP buyer and an RSU holder from
 * one day picked on the chart, under section 102 (every rule not verified until ES7). The chart
 * shows the marks and the gain pane; this panel holds the terms and the card at the crosshair.
 */
export function EquityComparePanel() {
  const s = useChartStore((st) => st.equityCompare);
  const set = useChartStore((s) => s.setEquityCompare);
  const picking = useUiStore((s) => s.equityPick);
  const setPicking = useUiStore((s) => s.setEquityPick);
  const bars = useChartDataStore((s) => s.data?.bars);
  const hoverIndex = useChartDataStore((s) => s.hoverIndex);
  const currency = useChartCurrency();
  const equity = useEquityStore();
  const specs = useIndicatorList();
  const [salaryError, setSalaryError] = useState<string | null>(null);
  // The chart's comparison (one query key): the chart draws it, the panel shows its card.
  const time = s?.time ?? null;
  const compare = useChartEquityCompare(useWorkspaceStore((w) => w.active)).query;
  const tab = useEquitySweepStore((st) => st.tab);
  const setTab = useEquitySweepStore((st) => st.setTab);
  const tabs = (
    <div className={styles.section}>
      <SegmentedControl
        label="Equity compare view"
        options={[
          { value: 'compare', label: 'Compare' },
          { value: 'sweep', label: 'Sweep' },
        ]}
        value={tab}
        onChange={setTab}
      />
    </div>
  );
  if (tab === 'sweep') {
    return (
      <div className={styles.panel}>
        {tabs}
        <EquitySweepTab settings={s ?? EQUITY_COMPARE_DEFAULTS} />
      </div>
    );
  }

  const pick = (
    <div className={styles.section}>
      {picking ? (
        <p className={styles.summary} role="status">
          Click a bar to set the purchase day (Esc cancels).{' '}
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setPicking(false);
            }}
          >
            Cancel
          </Button>
        </p>
      ) : (
        <Button
          size="sm"
          onClick={() => {
            setPicking(true);
          }}
        >
          <Crosshair size={14} aria-hidden="true" /> Pick on chart
        </Button>
      )}{' '}
      {!picking && time !== null && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            set(null);
          }}
        >
          Clear
        </Button>
      )}
    </div>
  );
  if (s === null || s.time === null) {
    return (
      <>
        {tabs}
        {pick}
        <EmptyState icon={<Crosshair size={20} />}>
          Pick the purchase day on the chart: a regular buyer, an ESPP buyer and an RSU holder from
          that day on.
        </EmptyState>
      </>
    );
  }
  const pct = (name: 'capital_rate' | 'marginal_rate', label: string, text: string) => (
    <NumberField
      label={label}
      text={text}
      unit="%"
      value={s[name] * 100}
      min={0}
      max={EQUITY_BOUNDS[name][1] * 100}
      step={1}
      onCommit={(v) => {
        set({ [name]: v / 100 });
      }}
    />
  );
  const source = (name: 'source' | 'rsu_source', label: string) => (
    <label className={styles.field}>
      {label}
      <select
        value={s[name]}
        onChange={(event) => {
          set({ [name]: event.target.value as EquitySource });
        }}
      >
        {EQUITY_SOURCES.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
  const check = (name: keyof EquityCompare, label: string) => (
    <label className={styles.check}>
      <input
        type="checkbox"
        checked={s[name] === true}
        onChange={(event) => {
          set({ [name]: event.target.checked });
        }}
      />
      {label}
    </label>
  );
  const salary = yearSalary(equity, new Date().getFullYear(), new Date().getFullYear());
  const fromSalary = async () => {
    setSalaryError(null);
    try {
      const tax = await fetchIncomeTax({
        salary,
        year: new Date().getFullYear(),
        points: equity.points,
      });
      set({ marginal_rate: Math.min(tax.marginal, EQUITY_BOUNDS.marginal_rate[1]) });
    } catch (error) {
      setSalaryError(error instanceof Error ? error.message : 'The tax could not be read');
    }
  };
  const spec = specs.data?.find((i) => i.id === 'espp_price');

  return (
    <div className={styles.panel}>
      {tabs}
      {pick}
      <div className={styles.settings}>
        <DateField
          label="Purchase day"
          value={day(s.time)}
          onChange={(value) => {
            if (value !== '') set({ time: barSeconds(value), sale_time: null });
          }}
        />
        <label className={styles.field}>
          24 months from
          <select
            value={s.start}
            onChange={(event) => {
              set({ start: event.target.value as EquityCompare['start'] });
            }}
          >
            <option value="purchase">The purchase</option>
            <option value="offering">The offering start</option>
          </select>
        </label>
        <NumberField
          label="Discount %"
          text="Discount"
          unit="%"
          value={s.discount}
          min={EQUITY_BOUNDS.discount[0]}
          max={EQUITY_BOUNDS.discount[1]}
          step={0.5}
          onCommit={(v) => {
            set({ discount: v });
          }}
        />
        <NumberField
          label="Lookback months"
          value={s.lookback_months}
          kind="count"
          min={EQUITY_BOUNDS.lookback_months[0]}
          max={EQUITY_BOUNDS.lookback_months[1]}
          step={1}
          onCommit={(v) => {
            set({ lookback_months: Math.round(v) });
          }}
        />
        {source('source', 'Source')}
        {source('rsu_source', 'RSU source')}
        {pct('capital_rate', 'Capital tax %', 'Capital tax')}
        {pct('marginal_rate', 'Marginal tax %', 'Marginal tax')}
        <Button
          size="sm"
          disabled={salary <= 0}
          title={salary <= 0 ? 'Set a salary in Planner › Equity first' : undefined}
          onClick={() => {
            void fromSalary();
          }}
        >
          From my salary
        </Button>
        {salaryError !== null && (
          <p className={styles.note} role="alert">
            {salaryError}
          </p>
        )}
        {check('vesting', 'RSU vests')}
        {s.vesting && (
          <NumberField
            label="Vests after months"
            text="After months"
            kind="count"
            value={s.vesting_months}
            min={EQUITY_BOUNDS.vesting_months[0]}
            max={EQUITY_BOUNDS.vesting_months[1]}
            step={1}
            onCommit={(v) => {
              set({ vesting_months: Math.round(v) });
            }}
          />
        )}
        {check('same_amount', 'Same amount')}
        {s.same_amount && (
          <NumberField
            label="Amount"
            kind="money"
            unit={currency}
            value={s.amount}
            above={0}
            max={EQUITY_BOUNDS.amount[1]}
            step={1000}
            onCommit={(v) => {
              set({ amount: v });
            }}
          />
        )}
        <NumberField
          label="Break-even return %"
          text="Break-even"
          unit="%"
          value={s.p * 100}
          min={EQUITY_BOUNDS.p[0] * 100}
          max={EQUITY_BOUNDS.p[1] * 100}
          step={5}
          onCommit={(v) => {
            set({ p: v / 100 });
          }}
        />
        <NumberField
          label="RSU kept %"
          text="RSU kept"
          unit="%"
          value={s.q * 100}
          min={EQUITY_BOUNDS.q[0] * 100}
          max={EQUITY_BOUNDS.q[1] * 100}
          step={5}
          onCommit={(v) => {
            set({ q: v / 100 });
          }}
        />
        {check('regular_breakeven', 'Regular break-even')}
        {check('rsu_breakeven', 'RSU break-even')}
      </div>
      <div className={styles.settings}>
        <SegmentedControl
          label="Unit"
          options={(['money', 'percent', 'annual'] as const).map((value) => ({
            value,
            label: UNIT_LABELS[value],
          }))}
          value={s.unit}
          onChange={(unit) => {
            set({ unit });
          }}
        />
        <SegmentedControl
          label="Gross or net"
          options={[
            { value: 'net', label: 'Net' },
            { value: 'gross', label: 'Gross' },
          ]}
          value={s.net ? 'net' : 'gross'}
          onChange={(v) => {
            set({ net: v === 'net' });
          }}
        />
        {check('show_regular', 'Regular line')}
        {check('show_espp', 'ESPP line')}
        {check('show_rsu', 'RSU line')}
        <Button
          size="sm"
          disabled={spec === undefined}
          onClick={() => {
            if (spec === undefined) return;
            addIndicator(spec, {
              discount: s.discount,
              lookback_months: s.lookback_months,
              source: s.source,
              rsu_line: true,
              rsu_source: s.rsu_source,
            });
          }}
        >
          Add to chart
        </Button>
      </div>
      <EquityCard
        result={compare.data ?? null}
        error={compare.error?.message ?? null}
        settings={s}
        at={
          hoverIndex === null && s.sale_time !== null
            ? s.sale_time
            : bars?.[hoverIndex ?? bars.length - 1]?.time
        }
        currency={currency}
      />
      <p className={`${styles.note} ${styles.section}`}>
        Not verified: the section 102 rules here (the 24 months, the work-income part, the rates)
        are a model until checked with a tax adviser. Planning only, not advice.
      </p>
    </div>
  );
}

type Buyer = EquityCompareResult['espp'];

function EquityCard({
  result,
  error,
  settings: s,
  at,
  currency,
}: {
  result: EquityCompareResult | null;
  error: string | null;
  settings: EquityCompare;
  /** The bar under the crosshair, else a sweep case's sale (ES3c), else the chart's last (a
   *  replay's cursor). */
  at: string | number | undefined;
  currency: string | undefined;
}) {
  if (result === null) {
    return error === null ? null : (
      <p className={styles.empty} role="alert">
        No comparison: {error}
      </p>
    );
  }
  const seconds = at === undefined ? Infinity : barSeconds(at);
  // Before the purchase: the purchase day itself.
  const i = Math.max(
    result.time.findLastIndex((t) => t <= seconds),
    0,
  );
  const t = result.time[i] ?? result.t0;
  const money = (v: number | null | undefined) =>
    format(v, 'money', currency === undefined ? {} : { currency });
  const frac = (v: number | null | undefined) => format(v, 'fraction');
  const buyers = [
    ['regular', result.regular],
    ['espp', result.espp],
    ...(result.rsu === null ? [] : [['rsu', result.rsu] as const]),
  ] as const;
  const after = t >= result.capital_time;
  const breakeven = after ? result.espp_breakeven.net_after : result.espp_breakeven.net_before;
  const espp = s.net ? result.espp.net : result.espp.gross;
  const regular = s.net ? result.regular.net : result.regular.gross;
  const esppPct = s.net ? result.espp.net_pct : result.espp.gross_pct;
  const regularPct = s.net ? result.regular.net_pct : result.regular.gross_pct;
  const ahead = (espp[i] ?? 0) - (regular[i] ?? 0);
  const aheadPoints = ((esppPct[i] ?? 0) - (regularPct[i] ?? 0)) * 100;
  return (
    <section className={styles.section} aria-label="Equity compare card">
      <h3 className={styles.heading}>
        {day(t)}: {format(result.days[i], 'count')} days held
      </h3>
      <div className={styles.scroll}>
        <table className={styles.table} aria-label="The three buyers">
          <thead>
            <tr>
              <th scope="col" />
              {buyers.map(([id]) => (
                <th key={id} scope="col">
                  {EQUITY_LABELS[id]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(
              [
                ['Cost', (b) => money(b.cost)],
                ['Value', (b) => money(b.value[i])],
                ['Gross', (b) => money(b.gross[i])],
                ['Gross %', (b) => frac(b.gross_pct[i])],
                ['Net', (b) => money(b.net[i])],
                ['Net %', (b) => frac(b.net_pct[i])],
                ['Annual net %', (b) => frac(b.annual_net[i])],
              ] satisfies [string, (b: Buyer) => string][]
            ).map(([label, cell]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {buyers.map(([id, b]) => (
                  <td key={id}>{cell(b)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.summary}>
        Tax track: {after ? 'after' : 'before'} the 24 months ({after ? 'from' : 'until'}{' '}
        {day(result.capital_time)}
        {result.rsu_capital_time !== result.capital_time &&
          `; the RSU's ${t >= result.rsu_capital_time ? 'from' : 'until'} ${day(result.rsu_capital_time)}`}
        )
        {result.vest_time !== null &&
          ` · RSU ${t >= result.vest_time ? 'vested' : 'unvested'} (vests ${day(result.vest_time)})`}
        .
      </p>
      <p className={styles.summary}>
        ESPP ahead by {money(ahead)} ({format(aheadPoints, 'number', { signed: true })} pp,{' '}
        {s.net ? 'net' : 'gross'}). Break-even ({frac(s.p)}):{' '}
        {money(s.net ? breakeven : result.espp_breakeven.gross)}.
      </p>
    </section>
  );
}
