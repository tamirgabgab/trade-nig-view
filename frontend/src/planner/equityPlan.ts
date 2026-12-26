import type { EquityPlanRequest, EquityWorldsRequest } from '../api/planner.ts';
import { type EquityData, START_YEAR_MIN } from '../store/equityStore.ts';
import { fxField } from '../store/fxChoice.ts';

/** The Equity tab's plan views (ES3 to ES5): each plan alone, both taxed together, and both
 *  over many worlds. */
export type EquityView = 'espp' | 'rsu' | 'together' | 'worlds';
/** The views of one result over history. */
export type PlanView = Exclude<EquityView, 'worlds'>;

export const MONTHS = [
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

/** The start years a plan's form offers: this year back to `START_YEAR_MIN`. */
export function startYears(now: number): (readonly [string, string])[] {
  return Array.from({ length: now - START_YEAR_MIN + 1 }, (_, i) => {
    const year = String(now - i);
    return [year, year] as const;
  });
}

const day = (year: number, month: number) => `${String(year)}-${String(month).padStart(2, '0')}-01`;

/**
 * The request of `view` (`/api/planner/equity-plan`), or why there is none yet: a missing stock,
 * salary or grant. Together sends both plans; each alone sends its own. `cpi`: Settings ›
 * Equity's assumed CPI after the known years (DEF9), sent so the run says what it used; none
 * for the Worlds, which move by each world's own CPI.
 */
export function planRequest(
  data: EquityData,
  view: PlanView,
  now: number,
  cpi?: number,
): EquityPlanRequest | string {
  const espp = view !== 'rsu';
  const rsu = view !== 'espp';
  if (espp && data.espp === null) return 'Set the ESPP stock above to see the plan.';
  if (rsu && data.rsu === null) return 'Set the RSU stock above to see the plan.';
  if (data.salary <= 0) return 'Type the gross salary to see the plan.';
  if (rsu && data.rsuPlan.grant <= 0) return 'Type the grant to see the plan.';
  const e = data.esppPlan;
  const r = data.rsuPlan;
  return {
    ...fxField(data.fxSource),
    ...(espp &&
      data.espp !== null && {
        espp: {
          symbol: data.espp,
          start: day(e.startYear, e.startMonth),
          contribution: e.contributionPct,
          discount: e.discountPct,
          lookback_months: e.offeringMonths,
          limit: e.limit,
          leftover: e.leftover,
          track: e.track,
          period_start: e.periodStart,
          sale: e.sale,
          hold_years: e.holdYears,
        },
      }),
    ...(rsu &&
      data.rsu !== null && {
        rsu: {
          symbol: data.rsu,
          start: day(r.startYear, r.startMonth),
          grant: r.grant,
          grant_in: r.grantIn,
          grants: r.grants,
          vest_years: r.vestYears,
          cliff_months: r.cliffMonths,
          vest_every: r.vestEvery,
          sale: r.sale,
          hold_years: r.holdYears,
        },
      }),
    salary: data.salary,
    growth_pct: data.growthPct,
    year: now,
    points: data.points,
    insurance: data.insurance,
    linkage: data.linkage,
    index_symbol: data.indexSymbol,
    ...(cpi === undefined ? {} : { assumed_cpi_pct: cpi }),
  };
}

/** The plans whose stock is set, both taxed together when both are; or why there is none. */
export function plansRequest(
  data: EquityData,
  now: number,
  cpi?: number,
): EquityPlanRequest | string {
  if (data.espp === null && data.rsu === null) return 'Set the ESPP or the RSU stock.';
  return planRequest(
    data,
    data.espp === null ? 'rsu' : data.rsu === null ? 'espp' : 'together',
    now,
    cpi,
  );
}

/**
 * The Worlds request (`/api/planner/equity-worlds`): the plans whose stock is set, both taxed
 * together when both are, with the Worlds settings; or why there is none yet.
 */
export function worldsRequest(data: EquityData, now: number): EquityWorldsRequest | string {
  // Each world's own CPI moves its tax tables: no assumed CPI is sent.
  const plan = plansRequest(data, now);
  if (typeof plan === 'string') return plan;
  const w = data.worlds;
  return {
    ...plan,
    mode: w.mode,
    method: w.method,
    runs: w.runs,
    seed: w.seed,
    block_months: w.blockMonths,
    years: w.years,
    stock_mean_pct: w.estimate ? null : w.meanPct,
    stock_sd_pct: w.estimate ? null : w.sdPct,
    savings: w.savings,
  };
}
