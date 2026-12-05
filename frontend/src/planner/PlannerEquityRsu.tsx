import { Card } from '../components/Card.tsx';
import {
  CLIFF_MAX,
  GRANT_MAX,
  GRANTS_MAX,
  HOLD_MAX,
  type RsuGrantIn,
  SALE_NAMES,
  useEquityStore,
  VEST_EVERY,
  VEST_YEARS_MAX,
} from '../store/equityStore.ts';
import { MONTHS, startYears } from './equityPlan.ts';
import styles from './Planner.module.css';
import { PlannerEquityPlan } from './PlannerEquityPlan.tsx';
import { PlannerField } from './PlannerField.tsx';
import { PlannerLearn } from './PlannerLearn.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';

const GRANT_IN: readonly (readonly [RsuGrantIn, string])[] = [
  ['value', 'A value in the stock’s currency'],
  ['shares', 'Shares'],
];
const EVERY = [
  ['1', 'Every month'],
  ['3', 'Every quarter'],
  ['12', 'Every year'],
] as const;
const RSU_SALES = SALE_NAMES.map(
  ([sale, name]) => [sale, sale === 'quick' ? 'On the vest day' : name] as const,
);

/** The RSU over history (ES4, ADR 0114): its grants, their vesting and how its lots are sold,
 *  then its results. */
export function PlannerEquityRsu({ hidden }: { hidden: boolean }) {
  const plan = useEquityStore((state) => state.rsuPlan);
  const set = useEquityStore((state) => state.updateRsu);
  const years = startYears(new Date().getFullYear());

  return (
    <>
      <Card title="RSU plan" className={styles.section}>
        <p className={styles.note}>
          The same grant every year from the first one. Each grant vests in equal tranches; the ones
          before the cliff vest on it. A lot’s 24 months run from its grant, and its work income is
          capped by the grant’s value (the 30 trading days before it).
        </p>
        <div className={styles.grid}>
          <PlannerSelect
            label="First grant year"
            value={String(plan.startYear)}
            options={years}
            onChange={(year) => {
              set({ startYear: Number(year) });
            }}
          />
          <PlannerSelect
            label="First grant month"
            value={String(plan.startMonth)}
            options={MONTHS}
            onChange={(month) => {
              set({ startMonth: Number(month) });
            }}
          />
          <PlannerField
            label="Grant"
            kind="money"
            value={plan.grant}
            max={GRANT_MAX}
            onChange={(value) => {
              set({ grant: value });
            }}
          />
          <PlannerSelect
            label="Grant in"
            value={plan.grantIn}
            options={GRANT_IN}
            onChange={(grantIn) => {
              set({ grantIn });
            }}
          />
          <PlannerField
            label="Grants, a year apart"
            kind="count"
            value={plan.grants}
            min={1}
            max={GRANTS_MAX}
            onChange={(value) => {
              set({ grants: value });
            }}
          />
          <PlannerField
            label="Vesting years"
            kind="count"
            value={plan.vestYears}
            min={1}
            max={VEST_YEARS_MAX}
            onChange={(value) => {
              set({ vestYears: value });
            }}
          />
          <PlannerField
            label="Cliff months"
            kind="count"
            value={plan.cliffMonths}
            max={CLIFF_MAX}
            onChange={(value) => {
              set({ cliffMonths: value });
            }}
          />
          <PlannerSelect
            label="Vests"
            value={String(plan.vestEvery)}
            options={EVERY}
            onChange={(every) => {
              set({ vestEvery: VEST_EVERY.find((v) => String(v) === every) ?? plan.vestEvery });
            }}
          />
          <PlannerSelect
            label="Sell each lot"
            value={plan.sale}
            options={RSU_SALES}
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
        </div>
        <PlannerLearn page="rsu">RSU</PlannerLearn>
      </Card>
      <PlannerEquityPlan view="rsu" hidden={hidden} />
    </>
  );
}
