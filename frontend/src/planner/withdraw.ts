import { format } from '../components/formatNumber.ts';
import { DEFAULT_OBJECTIVE, toObjective, type Objective } from './objective.ts';
import type {
  ModelRiskRequest,
  WithdrawRealization,
  WithdrawRequest,
  WithdrawRow,
  WithdrawManyRequest,
  WithdrawRetireRequest,
  WithdrawSimulateRequest,
} from '../api/planner.ts';
import {
  equityOf,
  toMarketRequest,
  toRequest,
  type PlannerForm,
  type WithdrawHome,
  type WithdrawMany,
  type WithdrawSettings,
} from '../store/plannerStore.ts';
import { isHistory, regimeIn, RISK_METHODS, toWorlds } from './worlds.ts';

/** An included apartment in the API's units. */
function toHome(home: WithdrawHome): NonNullable<WithdrawRequest['home']> {
  return {
    value: home.value,
    growth: home.growth,
    growth_pct: home.growthPct,
    use: home.use,
    rent: home.rent,
    vacancy_pct: home.vacancy,
    rent_tax_pct: home.rentTax,
    maintenance_pct: home.maintenance,
    insurance: home.insurance,
    loan: home.loan,
    loan_rate_pct: home.loanRate,
    loan_months: Math.round(home.loanYears * 12),
    loan_linked: home.loanLinked,
    role: home.role,
    sell_after_months: Math.round(home.sellAfter * 12),
    selling_pct: home.selling,
    early_repayment_pct: home.earlyRepayment,
    betterment: home.betterment,
    // Sent as typed: one without the other is refused with its reason, never dropped unsaid.
    cost: home.cost > 0 ? home.cost : null,
    bought: home.bought === '' ? null : home.bought,
  };
}

/** What the capital's purchase date does, by whether the tax base links a cost to an index. */
export const CAPITAL_BOUGHT = {
  linked:
    'With the average day it was bought, that cost is linked to its index (the CPI, or the dollar) from then; without it, from the first day.',
  nominal:
    'The day it was bought changes nothing on the nominal tax base: choose another one in Market, under Taxes.',
} as const;

/** The request of the Withdraw tab: its settings, and the Market form's mix, fees and taxes. */
export function toWithdraw(
  settings: WithdrawSettings,
  form: PlannerForm,
  objective: Objective = DEFAULT_OBJECTIVE,
): WithdrawRequest {
  const market = toRequest(form);
  // From the Market tab's plan: its lots are the account, from its last day on, on its own mix.
  const plan = settings.source === 'plan';
  return {
    start: plan ? form.end : settings.start,
    months: Math.round(settings.years * 12),
    capital: plan ? 0 : settings.capital,
    // With the Equity tab's sales when the Market tab adds them (ES5).
    plan: plan ? { ...market, equity: equityOf(form) } : null,
    cost_share_pct: settings.costShare,
    bought: plan || settings.bought === '' ? null : settings.bought,
    rule: {
      kind: settings.rule,
      amount: settings.amount,
      indexed: settings.indexed,
      percent: settings.percent,
      // A target of 0 is the account's value on the first day; a most of 0, none.
      target: settings.target > 0 ? settings.target : null,
      least: settings.least,
      most: settings.most > 0 ? settings.most : null,
      cap: settings.cap,
      floor: settings.floor,
      monthly: settings.monthly,
      rate: settings.rate,
      rail: settings.rail,
      step: settings.step,
      skip: settings.skip,
      protect: settings.protect,
      real_return: settings.realReturn,
      bequest: settings.bequest,
      rise: settings.rise,
      fall: settings.fall,
    },
    returns: { mode: plan ? 'mix' : settings.returns, yearly_pct: settings.yearly },
    market: {
      assets: market.assets,
      use_fx: market.use_fx,
      ...(market.fx_source != null && { fx_source: market.fx_source }),
      fees: market.fees,
      taxes: market.taxes,
    },
    inflation: market.inflation,
    home: settings.home.include ? toHome(settings.home) : null,
    needs: toNeeds(settings),
    objective: toObjective(objective),
  };
}

/** The needs in the API's units (null: none), with the tab's one date of birth. */
function toNeeds({
  needs,
  retire,
}: WithdrawSettings): NonNullable<WithdrawRequest['needs']> | null {
  if (needs.pension <= 0 && needs.extra === 0 && needs.events.length === 0) return null;
  return {
    birth: retire.birth,
    pension: needs.pension,
    pension_age: needs.pensionAge,
    extra_pct: needs.extra,
    events: needs.events.map((e) => ({
      kind: e.kind,
      amount: e.amount,
      on: e.on,
      every_years: Math.round(e.every),
      label: e.label,
    })),
  };
}

/** The plan over every start of history. */
export const toWithdrawStudy = (
  settings: WithdrawSettings,
  form: PlannerForm,
  objective?: Objective,
): WithdrawManyRequest => ({
  ...toWithdraw(settings, form, objective),
  sustain_pct: settings.many.sustain,
  solve_capital: solving(settings),
});

/** Only a mean measured on history has an uncertainty to draw: not a typed or modelled one. */
export const measuredMean = (many: WithdrawMany, assumed: boolean) =>
  isHistory(many.method)
    ? !many.rescale
    : many.method === 'monte_carlo' && !assumed && many.estimate;

/** The smallest capital that lasts is looked for: asked, and from a capital entered. */
const solving = (settings: WithdrawSettings) =>
  settings.many.solveCapital && settings.source !== 'plan';

/** The plan over simulated worlds. */
export function toWithdrawSimulate(
  settings: WithdrawSettings,
  form: PlannerForm,
  objective?: Objective,
): WithdrawSimulateRequest {
  const { many } = settings;
  // From the Market tab's plan the account grows by the mix, whatever the hidden select holds.
  const assumed = settings.source !== 'plan' && settings.returns === 'assumed';
  // A modelled market (K2's family as one market too): on an assumed return the mean is that
  // return and only the volatility is typed; on the mix both are estimated from it, or both typed.
  const typed =
    (many.method === 'monte_carlo' || many.method === 'families') && (assumed || !many.estimate);
  return {
    ...toWithdraw(settings, form, objective),
    ...toWorlds(many.method, many),
    sustain_pct: many.sustain,
    solve_capital: solving(settings),
    method: many.method,
    // Whole numbers for the API, whatever was typed.
    runs: Math.round(many.runs),
    seed: Math.round(many.seed),
    block_months: Math.round(many.block),
    market_mean_pct: typed && !assumed ? many.mean : null,
    market_sd_pct: typed ? many.sd : null,
  };
}

/**
 * The plan on each ticked method (TY11): K2's family and the two regimes as typed, whatever the
 * form's method, and on an assumed return the typed volatility a modelled market needs.
 */
export function toModelRisk(
  settings: WithdrawSettings,
  form: PlannerForm,
  objective?: Objective,
): ModelRiskRequest {
  const worlds = toWithdrawSimulate(settings, form, objective);
  const assumed = settings.source !== 'plan' && settings.returns === 'assumed';
  return {
    ...worlds,
    family: settings.many.family,
    regimes: { bull: regimeIn(settings.many.bull), bear: regimeIn(settings.many.bear) },
    market_sd_pct: assumed ? settings.many.sd : (worlds.market_sd_pct ?? null),
    methods: RISK_METHODS.filter((m) => settings.many.risk[m]),
  };
}

/**
 * Both phases of the plan (M6): the Market tab's deposits, then the withdrawals from their lots,
 * on every start or world, with the capital and its cost share on the plan's first day.
 */
export function toWithdrawRetire(
  settings: WithdrawSettings,
  form: PlannerForm,
  vehiclesSustainable = false,
  objective?: Objective,
): WithdrawRetireRequest {
  const { retire } = settings;
  const simulate = toWithdrawSimulate(settings, form, objective);
  return {
    ...simulate,
    // Each savings vehicle the Market tab compares runs beside the plain account.
    plan: toMarketRequest(form),
    capital: retire.capital,
    cost_share_pct: retire.costShare,
    bought: retire.bought === '' ? null : retire.bought,
    runs: Math.round(retire.runs),
    retire: {
      birth: retire.birth,
      early_pct: retire.early,
      provident: retire.provident,
      retirement_age: Math.round(retire.retirementAge),
    },
    // Two phases play no crisis first (the box is hidden).
    stress: null,
    // A typed mean has no uncertainty to draw: the box is hidden then, and ignored.
    uncertain_mean: retire.uncertain && measuredMean(settings.many, false),
    vehicles_sustainable: vehiclesSustainable,
  };
}

/** Years from `from` to `day` (both `YYYY-MM-DD`), in whole months: an age, say. */
export function yearsBetween(from: string, day: string): number {
  const [by = 0, bm = 1, bd = 1] = from.split('-').map(Number);
  const [y = 0, m = 1, d = 1] = day.split('-').map(Number);
  const months = (y - by) * 12 + (m - bm) - (d < bd ? 1 : 0);
  return months / 12;
}

/**
 * What is left of the realizations, as the histogram shows it (shekels or a share of what there
 * was on the first day; of the first day or nominal), and how many ran out. The ones that ran
 * out are counted apart: an account that ran out holds nothing. With an apartment (`all`) they
 * still hold its worth, so they stay among the values.
 */
export function leftValues(
  realizations: readonly WithdrawRealization[],
  startWorth: number,
  unit: { percent: boolean; real: boolean; all?: boolean },
): { values: number[]; ranOut: number } {
  const lasted = realizations.filter((r) => r.depleted_month === null);
  // Both phases: each realization against what its own switch handed over.
  const scale = (r: WithdrawRealization) => (unit.percent ? (r.switch_value ?? startWorth) : 1);
  return {
    values: (unit.all ? realizations : lasted).map(
      (r) => (unit.real ? r.left_real : r.left) / scale(r),
    ),
    ranOut: realizations.length - lasted.length,
  };
}

/**
 * A plan's rule in words: `₪4,000.00 a month, net`, `5% of the account a year` or `Above a
 * target of ₪800,000.00`.
 */
export function ruleLabel(settings: WithdrawSettings): string {
  if (settings.rule === 'target') {
    return settings.target > 0
      ? `Above a target of ${format(settings.target, 'money', { currency: '₪' })}`
      : 'Above the first day’s value';
  }
  const percent = (value: number) => format(value, 'percent');
  switch (settings.rule) {
    case 'fixed':
      return `${format(settings.amount, 'money', { currency: '₪' })} a month, net`;
    case 'guardrails':
      return `Guardrails from ${percent(settings.rate)} a year`;
    case 'vpw':
      return `VPW at ${percent(settings.realReturn)} real a year`;
    case 'dynamic':
      return `${percent(settings.percent)} a year, ±${percent(settings.rise)} at most`;
    default:
      return `${String(settings.percent)}% of the account a year`;
  }
}

/** A form's mix in words: `SPY 60%, QQQ 40%`, the shares as the request will carry them. */
export function mixLabel(form: PlannerForm): string {
  const assets = toRequest(form).assets;
  const total = assets.reduce((sum, asset) => sum + asset.weight, 0) || 1;
  return assets
    .map((a) => `${a.symbol} ${String(Math.round((a.weight / total) * 100))}%`)
    .join(', ');
}

/** A year of the plan: its months added up, and the balance at its end. */
export interface WithdrawYear {
  year: number;
  months: number;
  net: number;
  netReal: number;
  tax: number;
  /** Account fees and commissions. */
  costs: number;
  balance: number;
  /** The apartment's cash in the year, and its worth at the year's end (0 once sold). */
  homeCash: number;
  home: number;
  /** A target rule's money from outside in the year. */
  injected: number;
  /** The dated needs paid in the year (TY3). */
  spent: number;
}

/** The monthly rows by year of the plan (the start row has no month of its own). */
export function byYear(rows: readonly WithdrawRow[]): WithdrawYear[] {
  const years: WithdrawYear[] = [];
  for (const row of rows) {
    if (row.month === 0) continue;
    const index = Math.floor((row.month - 1) / 12);
    const year = (years[index] ??= {
      year: index + 1,
      months: 0,
      net: 0,
      netReal: 0,
      tax: 0,
      costs: 0,
      balance: 0,
      homeCash: 0,
      home: 0,
      injected: 0,
      spent: 0,
    });
    year.months += 1;
    year.net += row.net;
    year.netReal += row.net_real;
    year.tax += row.tax;
    year.costs += row.fee + row.commission;
    year.balance = row.balance;
    year.homeCash += row.home_cash;
    year.home = row.home;
    year.injected += row.injected;
    year.spent += row.spent;
  }
  return years;
}

/** Why the plan cannot be tracked (one account only, TY10), as the backend refuses it; null: it can. */
export function untrackable(request: WithdrawSimulateRequest): string | null {
  if (request.plan != null) {
    return 'A plan from the Market tab cannot be tracked: give the account a capital of its own.';
  }
  if (request.home != null) return 'A plan with an apartment cannot be tracked: one account only.';
  if (request.rule.kind === 'target' && request.rule.monthly) {
    return 'A target decided every month cannot be tracked: decide it once a year.';
  }
  return null;
}
