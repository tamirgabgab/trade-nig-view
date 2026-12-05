import { Card } from '../components/Card.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import {
  CONTRIBUTION_MAX,
  DISCOUNT_MAX,
  type EsppLeftover,
  type EsppPeriodStart,
  type EsppTrack,
  HOLD_MAX,
  OFFERING_MAX,
  SALE_NAMES,
  useEquityStore,
} from '../store/equityStore.ts';
import { MONTHS, startYears } from './equityPlan.ts';
import styles from './Planner.module.css';
import { PlannerEquityPlan } from './PlannerEquityPlan.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';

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

/** The ESPP over history (ES3, ADR 0113): its terms and how its lots are sold, then its results. */
export function PlannerEquityEspp({ hidden }: { hidden: boolean }) {
  const plan = useEquityStore((state) => state.esppPlan);
  const set = useEquityStore((state) => state.updateEspp);
  const years = startYears(new Date().getFullYear());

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
        </div>
        <PlannerLearn page="espp">ESPP</PlannerLearn>
      </Card>
      <PlannerEquityPlan view="espp" hidden={hidden} />
    </>
  );
}
