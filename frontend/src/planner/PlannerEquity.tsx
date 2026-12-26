import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { fetchIncomeTax } from '../api/planner.ts';
import { format } from '../components/formatNumber.ts';
import { Notice } from '../components/Notice.tsx';
import { useDebounced } from '../components/lab/useDebounced.ts';
import { EQUITY_VIEW_KEY } from '../store/browserStore.ts';
import {
  GROWTH_MAX,
  GROWTH_MIN,
  POINTS_MAX,
  SALARY_MAX,
  equitySnapshot,
  useEquityStore,
  yearSalary,
} from '../store/equityStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import type { EquityView } from './equityPlan.ts';
import { EquityDefaultButtons } from './EquityDefaultButtons.tsx';
import { INSURANCE_NOTE, LINKAGE, LINKAGE_NOTE } from './equityNames.ts';
import styles from './Planner.module.css';
import { PlannerEquityEspp } from './PlannerEquityEspp.tsx';
import { PlannerEquityPlan } from './PlannerEquityPlan.tsx';
import { PlannerEquityRsu } from './PlannerEquityRsu.tsx';
import { PlannerEquityStock } from './PlannerEquityStock.tsx';
import { PlannerEquityWorlds } from './PlannerEquityWorlds.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { resetInputs } from './scenarioState.ts';

const VIEWS: readonly EquityView[] = ['espp', 'rsu', 'together', 'worlds'];

/** The view the tab opens on: Settings › Equity's, or the last one shown (DEF9). */
function openView(): EquityView {
  const open = useSettingsStore.getState().equity.open_view;
  if (open !== 'last') return open;
  try {
    return VIEWS.find((v) => v === localStorage.getItem(EQUITY_VIEW_KEY)) ?? 'espp';
  } catch {
    return 'espp'; // storage blocked
  }
}

/** The years the tax line can be read for: the first table (2022) to four years ahead. */
function taxYears(now: number): (readonly [string, string])[] {
  return Array.from({ length: now + 5 - 2022 }, (_, i) => {
    const year = String(2022 + i);
    return [year, year] as const;
  });
}

/**
 * The Equity tab (ES2, ADR 0107): the employer's ESPP and RSU stocks, which the chart and the
 * watchlist mark, and the salary with its year's tax through ES1's engine; then the plans over
 * history, each alone or both taxed together (ES3 and ES4, ADRs 0113 and 0114), and both over
 * many worlds (ES5, ADR 0116).
 */
export function PlannerEquity({ hidden }: { hidden: boolean }) {
  const now = new Date().getFullYear();
  const [year, setYear] = useState(String(now));
  const [view, setShown] = useState(openView);
  const setView = (next: EquityView) => {
    setShown(next);
    try {
      localStorage.setItem(EQUITY_VIEW_KEY, next);
    } catch {
      // storage blocked: the view is not remembered
    }
  };
  const cpi = useSettingsStore((s) => s.equity.assumed_cpi_pct);
  const data = useEquityStore();
  const symbols = useSymbols();
  const known = useMemo(() => symbols.data?.map((s) => s.symbol) ?? null, [symbols.data]);
  const salary = yearSalary(data, Number(year), now);
  // Asked once the typing stops: a field applies every number typed on the way (2, 25, 250…).
  const asked = useDebounced(
    { salary, year: Number(year), points: data.points, assumed_cpi_pct: cpi },
    300,
  );
  const tax = useQuery({
    queryKey: ['planner', 'income-tax', asked],
    queryFn: () => fetchIncomeTax(asked),
    enabled: !hidden && asked.salary > 0,
    placeholderData: keepPreviousData,
  });
  const t = tax.data;
  const money = (value: number) => format(value, 'money', { currency: '₪' });

  return (
    <div
      className={styles.page}
      role="tabpanel"
      id="planner-panel-equity"
      aria-labelledby="planner-tab-equity"
      hidden={hidden}
    >
      <div className={styles.form}>
        <h1 className={styles.title}>Planner: employee equity</h1>
        <Card title="The employer’s stock" className={styles.section}>
          <p className={styles.note}>
            The chart and the watchlist mark these symbols. One for each plan; they may be the same
            one. A watchlist row’s menu sets them too.
          </p>
          <div className={styles.grid}>
            <PlannerEquityStock
              label="ESPP stock"
              symbol={data.espp}
              known={known}
              apply={(symbol) => {
                data.setStock('espp', symbol);
              }}
            />
            <PlannerEquityStock
              label="RSU stock"
              symbol={data.rsu}
              known={known}
              apply={(symbol) => {
                data.setStock('rsu', symbol);
              }}
            />
          </div>
          <datalist id="planner-equity-symbols">
            {known?.map((symbol) => (
              <option key={symbol} value={symbol} />
            ))}
          </datalist>
        </Card>
        <Card title="Salary" className={styles.section}>
          <p className={styles.note}>
            The gross salary is taken as the taxable income: pension deposits and their credits are
            left out.
          </p>
          <div className={styles.grid}>
            <PlannerField
              label="Gross salary ₪ a month"
              text="Gross salary a month"
              unit="₪"
              kind="money"
              value={data.salary}
              max={SALARY_MAX}
              onChange={(value) => {
                data.update({ salary: value });
              }}
            />
            <PlannerField
              label="Salary growth % a year"
              text="Growth a year"
              unit="%"
              kind="percent"
              value={data.growthPct}
              min={GROWTH_MIN}
              max={GROWTH_MAX}
              step={0.1}
              onChange={(value) => {
                data.update({ growthPct: value });
              }}
            />
            <PlannerField
              label="Credit points"
              value={data.points}
              max={POINTS_MAX}
              step={0.25}
              onChange={(value) => {
                data.update({ points: value });
              }}
            />
          </div>
        </Card>
        <Card title="The year’s tax" className={styles.section}>
          <div className={styles.grid}>
            <PlannerSelect
              label="Tax year"
              value={year}
              options={taxYears(now)}
              onChange={setYear}
            />
          </div>
          {data.salary <= 0 ? (
            <p className={styles.note}>Type the gross salary to see the year’s tax.</p>
          ) : tax.isError ? (
            <p className={styles.note} role="alert">
              The tax could not be computed: {tax.error.message}
            </p>
          ) : t === undefined ? (
            <p className={styles.note}>Computing…</p>
          ) : (
            <>
              <p className={styles.note}>
                Salary {money(salary)} a year: income tax {money(t.income)}
                {t.surtax > 0 && <>, surtax {money(t.surtax)}</>}, National Insurance and health{' '}
                {money(t.insurance)}, net {money(t.net)}. The marginal rate:{' '}
                <strong>{format(t.marginal, 'fraction')}</strong> on {money(1_000)} more in one
                month.
              </p>
              {(!t.verified || t.assumed) && (
                <Notice>
                  {!t.verified &&
                    'Not verified: a rule of these tables was not read in an official document. '}
                  {t.assumed &&
                    `From 2027 National Insurance’s limits, and from 2028 the tax amounts, move by an assumed ${format(t.assumed_cpi_pct, 'percent')} CPI a year.`}
                </Notice>
              )}
            </>
          )}
          <PlannerLearn page="income-tax">Income tax</PlannerLearn>
        </Card>
        <Card title="Both plans" className={styles.section}>
          <div className={styles.grid}>
            <PlannerEquityStock
              label="Compared index"
              symbol={data.indexSymbol}
              known={known}
              clearable={false}
              apply={(symbol) => {
                if (symbol !== null) data.setIndex(symbol);
              }}
            />
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={data.insurance}
                onChange={(event) => {
                  data.update({ insurance: event.target.checked });
                }}
              />
              National Insurance and health on the work income
            </label>
            <PlannerSelect
              label="Cost linked to"
              value={data.linkage}
              options={LINKAGE}
              onChange={(linkage) => {
                data.update({ linkage });
              }}
            />
          </div>
          {!data.insurance && <p className={styles.note}>{INSURANCE_NOTE}</p>}
          <p className={styles.note}>{LINKAGE_NOTE}</p>
          <PlannerLearn page="section-102">Section 102</PlannerLearn>
        </Card>
        <div className={styles.actions}>
          <Button
            onClick={() => {
              resetInputs(useEquityStore.getState().reset, equitySnapshot);
            }}
          >
            Reset inputs
          </Button>
          {/* The plans' terms and Worlds of a new plan (DEF9); not the stocks or the sums. */}
          <EquityDefaultButtons screen="plan" />
        </div>
      </div>
      {/* The plans on the results side (UX13: in the form column the side stayed blank). */}
      <div className={styles.results}>
        <Tabs
          id="planner-equity"
          label="Plan"
          tabs={[
            ['espp', 'ESPP'],
            ['rsu', 'RSU'],
            ['together', 'Together'],
            ['worlds', 'Worlds'],
          ]}
          value={view}
          onChange={setView}
        />
        <div {...tabPanel('planner-equity', view)}>
          {view === 'espp' ? (
            <PlannerEquityEspp hidden={hidden} />
          ) : view === 'rsu' ? (
            <PlannerEquityRsu hidden={hidden} />
          ) : view === 'together' ? (
            <PlannerEquityPlan view="together" hidden={hidden} />
          ) : null}
          {/* Kept mounted: a run going on in the background survives a look at another view. */}
          <div hidden={view !== 'worlds'}>
            <PlannerEquityWorlds />
          </div>
        </div>
      </div>
    </div>
  );
}
