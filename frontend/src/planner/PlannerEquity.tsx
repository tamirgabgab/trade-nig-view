import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { fetchIncomeTax } from '../api/planner.ts';
import { format } from '../components/formatNumber.ts';
import { Notice } from '../components/Notice.tsx';
import { useDebounced } from '../components/lab/useDebounced.ts';
import {
  GROWTH_MAX,
  GROWTH_MIN,
  POINTS_MAX,
  SALARY_MAX,
  useEquityStore,
  yearSalary,
} from '../store/equityStore.ts';
import { Card } from '../components/Card.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import type { EquityView } from './equityPlan.ts';
import styles from './Planner.module.css';
import { PlannerEquityEspp } from './PlannerEquityEspp.tsx';
import { PlannerEquityPlan } from './PlannerEquityPlan.tsx';
import { PlannerEquityRsu } from './PlannerEquityRsu.tsx';
import { PlannerEquityStock } from './PlannerEquityStock.tsx';
import { PlannerEquityWorlds } from './PlannerEquityWorlds.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';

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
  const [view, setView] = useState<EquityView>('espp');
  const data = useEquityStore();
  const symbols = useSymbols();
  const known = useMemo(() => symbols.data?.map((s) => s.symbol) ?? null, [symbols.data]);
  const salary = yearSalary(data, Number(year), now);
  // Asked once the typing stops: a field applies every number typed on the way (2, 25, 250…).
  const asked = useDebounced({ salary, year: Number(year), points: data.points }, 300);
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
                    'Not verified: the tables are copied from the Tax Authority’s and National Insurance’s, unchecked (ES7). '}
                  {t.assumed &&
                    'From 2027 National Insurance’s limits, and from 2028 the tax amounts, move by an assumed 2% CPI a year.'}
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
          </div>
          <PlannerLearn page="section-102">Section 102</PlannerLearn>
        </Card>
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
