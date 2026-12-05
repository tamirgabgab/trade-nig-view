import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { type EquityPlanRequest, fetchEquityPlan } from '../api/planner.ts';
import { Card } from '../components/Card.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { useDebounced } from '../components/lab/useDebounced.ts';
import {
  CONTRIBUTION_MAX,
  DISCOUNT_MAX,
  type EsppLeftover,
  type EsppPeriodStart,
  type EsppTrack,
  HOLD_MAX,
  OFFERING_MAX,
  SALE_NAMES,
  START_YEAR_MIN,
  useEquityStore,
} from '../store/equityStore.ts';
import styles from './Planner.module.css';
import { PlannerEquityEsppResults } from './PlannerEquityEsppResults.tsx';
import { PlannerEquityStock } from './PlannerEquityStock.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';

const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
].map((name, i) => [String(i + 1), name] as const);

const LEFTOVER: readonly (readonly [EsppLeftover, string])[] = [
  ['carry', 'Carried to the next offering'],
  ['fraction', 'Bought as a fraction of a share'],
  ['refund', 'Refunded'],
];
const TRACK: readonly (readonly [EsppTrack, string])[] = [
  ['102', 'Section 102, capital track'],
  ['3i', 'Section 3(i)'],
];
const PERIOD: readonly (readonly [EsppPeriodStart, string])[] = [
  ['purchase', 'The purchase'],
  ['offering', 'The offering’s start'],
];

/**
 * The ESPP over history (ES3, ADR 0112): its terms and how its lots are sold, then each lot's
 * tax a year over all of them, asked once the typing stops (no job: it takes milliseconds).
 */
export function PlannerEquityEspp({
  hidden,
  known,
}: {
  hidden: boolean;
  known: readonly string[] | null;
}) {
  const data = useEquityStore();
  const plan = data.esppPlan;
  const set = data.updateEspp;
  const now = new Date().getFullYear();
  const years = Array.from({ length: now - START_YEAR_MIN + 1 }, (_, i) => {
    const year = String(now - i);
    return [year, year] as const;
  });
  const request: EquityPlanRequest | null =
    data.espp === null || data.salary <= 0
      ? null
      : {
          espp: {
            symbol: data.espp,
            start: `${String(plan.startYear)}-${String(plan.startMonth).padStart(2, '0')}-01`,
            contribution: plan.contributionPct,
            discount: plan.discountPct,
            lookback_months: plan.offeringMonths,
            limit: plan.limit,
            leftover: plan.leftover,
            track: plan.track,
            period_start: plan.periodStart,
            sale: plan.sale,
            hold_years: plan.holdYears,
          },
          salary: data.salary,
          growth_pct: data.growthPct,
          year: now,
          points: data.points,
          insurance: data.insurance,
          index_symbol: data.indexSymbol,
        };
  const asked = useDebounced(request, 300);
  const result = useQuery({
    queryKey: ['planner', 'equity-plan', asked],
    queryFn: () => fetchEquityPlan(asked as EquityPlanRequest),
    enabled: !hidden && asked !== null,
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <Card title="ESPP plan" className={styles.section}>
        <p className={styles.note}>
          Offerings run back to back from the first one’s start. Each month puts aside a share of
          that year’s salary; the purchase price is the discount off the lower of the offering’s
          first and last closes.
        </p>
        <div className={styles.grid}>
          <PlannerSelect
            label="First offering year"
            value={String(plan.startYear)}
            options={years}
            onChange={(year) => {
              set({ startYear: Number(year) });
            }}
          />
          <PlannerSelect
            label="First offering month"
            value={String(plan.startMonth)}
            options={MONTHS}
            onChange={(month) => {
              set({ startMonth: Number(month) });
            }}
          />
          <PlannerField
            label="Contribution % of the salary"
            text="Contribution of the salary"
            unit="%"
            kind="percent"
            value={plan.contributionPct}
            max={CONTRIBUTION_MAX}
            step={0.5}
            onChange={(value) => {
              set({ contributionPct: value });
            }}
          />
          <PlannerField
            label="Discount %"
            text="Discount"
            unit="%"
            kind="percent"
            value={plan.discountPct}
            max={DISCOUNT_MAX}
            onChange={(value) => {
              set({ discountPct: value });
            }}
          />
          <PlannerField
            label="Offering months"
            kind="count"
            value={plan.offeringMonths}
            min={1}
            max={OFFERING_MAX}
            onChange={(value) => {
              set({ offeringMonths: value });
            }}
          />
          <PlannerSelect
            label="Short of a whole share"
            value={plan.leftover}
            options={LEFTOVER}
            onChange={(leftover) => {
              set({ leftover });
            }}
          />
          <PlannerSelect
            label="Tax track"
            value={plan.track}
            options={TRACK}
            onChange={(track) => {
              set({ track });
            }}
          />
          <PlannerSelect
            label="24 months from"
            value={plan.periodStart}
            options={PERIOD}
            disabled={plan.track === '3i'}
            onChange={(periodStart) => {
              set({ periodStart });
            }}
          />
          <PlannerSelect
            label="Sell each lot"
            value={plan.sale}
            options={SALE_NAMES}
            onChange={(sale) => {
              set({ sale });
            }}
          />
          <PlannerField
            label="Years held"
            kind="count"
            value={plan.holdYears}
            min={1}
            max={HOLD_MAX}
            disabled={plan.sale !== 'hold'}
            onChange={(value) => {
              set({ holdYears: value });
            }}
          />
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
              checked={plan.limit}
              onChange={(event) => {
                set({ limit: event.target.checked });
              }}
            />
            $25,000 a year limit
          </label>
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
      </Card>
      <Card title="ESPP results" className={styles.section}>
        {data.espp === null ? (
          <p className={styles.note}>Set the ESPP stock above to see the plan.</p>
        ) : data.salary <= 0 ? (
          <p className={styles.note}>Type the gross salary to see the plan.</p>
        ) : result.isError ? (
          <p className={styles.note} role="alert">
            The plan could not be computed: {result.error.message}
          </p>
        ) : result.data === undefined ? (
          <p className={styles.note}>Computing…</p>
        ) : (
          <PlannerEquityEsppResults
            plan={result.data}
            sale={plan.sale}
            holdYears={plan.holdYears}
          />
        )}
      </Card>
    </>
  );
}
