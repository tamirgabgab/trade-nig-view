import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { DepositRuleIn, EquityPlanRequest, MarketRequest } from '../api/planner.ts';
import { plansRequest } from '../planner/equityPlan.ts';
import { sanitizeObjective, type Objective } from '../planner/objective.ts';
import { DEFAULT_SIMULATION, type SimulationSettings } from '../planner/simulation.ts';
import {
  DEFAULT_WORLDS,
  RISK_METHODS,
  WORLD_METHODS,
  type RiskMethod,
  type WorldMethod,
  type WorldsChoice,
} from '../planner/worlds.ts';
import { DISTRIBUTIONS } from '../api/synthetic.ts';
import { useEquityStore } from './equityStore.ts';
import { useIssuerStore } from './issuerStore.ts';
import { fxField, fxNow, readFxChoice, type FxChoice } from './fxChoice.ts';
import {
  FORM_FIELDS,
  TABLES,
  TARGETS,
  WITHDRAW_FIELDS,
  atDefault,
  readFollowing,
  stillFollowing,
  withSettings,
  type FollowTarget,
  type Follows,
} from './plannerFollow.ts';
import { PLANNER_DEFAULTS as P, type PlannerSettings } from './plannerSettings.ts';
import { useSettingsStore } from './settingsStore.ts';
import { takeNewest } from './newestPlan.ts';

type Fill = NonNullable<MarketRequest['fill']>;
type Taxes = NonNullable<MarketRequest['taxes']>;
type Inflation = NonNullable<MarketRequest['inflation']>;

export interface PlannerAsset {
  symbol: string;
  weight: number;
  currency: 'USD' | 'ILS';
  /** Assumed yearly dividend yield in %, for price-only series. */
  dividendYield: number;
  /** Tax withheld abroad on its dividends in %; absent in forms saved before M4. */
  withheld?: number;
  /** Its weight on the sale day when the glide path is on (TY4); absent: its weight now. */
  glide?: number;
}

export interface PlannerDeposit {
  date: string;
  amount: number;
  /** 'HH:MM' local time of the purchase, or '' when unknown. */
  time: string;
}

export interface PlannerRecurring {
  start: string;
  amount: number;
  everyMonths: number;
  count: number;
  indexed: boolean;
}

/** From month `month` of the plan on: the Bank of Israel rate and the yearly inflation, in %. */
export interface RateStep {
  month: number;
  rate: number;
  inflation: number;
}

/**
 * A rate and inflation scenario (M3, ADR 0093): when on, it replaces the index chosen above and
 * every Bank of Israel rate of the plan, the apartments' own rates included.
 */
export interface RateScenarioForm {
  on: boolean;
  kind: 'steps' | 'period';
  steps: RateStep[];
  /** 'YYYY-MM': the period of history moved to the plan's first day. */
  period: string;
}

export const DEFAULT_RATE_SCENARIO: RateScenarioForm = {
  on: false,
  kind: 'steps',
  steps: [{ month: 0, rate: 4.5, inflation: 2.5 }],
  period: '2008-01',
};

/** A savings vehicle's terms (M5): its yearly ceiling in 2026 shekels, and its rates in %. */
export interface VehicleTerms {
  ceiling: number;
  management: number;
  deposit: number;
  gains: number;
}

/** How the deposits are bought (TY4, ADR 0205): as typed, along a value path, or kept in cash
 *  for a fall; and the glide path from today's weights to the assets' `glide` ones. */
export interface DepositRuleForm {
  kind: DepositRuleIn['kind'];
  returnPct: number;
  real: boolean;
  mostTimes: number;
  sell: boolean;
  fallPct: number;
  sharePct: number;
  spreadPct: number;
  interestTaxPct: number;
  glide: boolean;
  steps: boolean;
}

export const DEFAULT_RULE: DepositRuleForm = {
  kind: 'as_typed',
  returnPct: 5,
  real: true,
  mostTimes: 3,
  sell: false,
  fallPct: 10,
  sharePct: 100,
  spreadPct: 0.5,
  interestTaxPct: 15,
  glide: false,
  steps: false,
};

/** The market side's inputs (percentages in %, money in shekels). */
export interface PlannerForm {
  assets: PlannerAsset[];
  useFx: boolean;
  /** The dollar rate's source (DEF5): see `FxChoice`. */
  fxSource: FxChoice;
  deposits: PlannerDeposit[];
  recurring: PlannerRecurring[];
  end: string;
  fees: { deposit: number; buy: number; sell: number; management: number; monthly: number };
  taxes: {
    gains: number;
    dividend: number;
    base: NonNullable<Taxes['base']>;
    timing: NonNullable<Taxes['timing']>;
    rebalance: boolean;
    shield: boolean;
  };
  fill: {
    mode: NonNullable<Fill['mode']>;
    granularity: NonNullable<Fill['granularity']>;
    random: boolean;
  };
  inflation: {
    mode: NonNullable<Inflation['mode']>;
    mean: number;
    sd: number;
    persistence: number;
    random: boolean;
    scenario: RateScenarioForm;
  };
  /** The same deposits in a study fund and a provident fund too (M5). */
  vehicles: { on: boolean; study: VehicleTerms; provident: VehicleTerms };
  /** The Equity tab's sales and refunds added as deposits (ES5). */
  equity: boolean;
  rule: DepositRuleForm;
  /** A net value to solve for, in shekels of the first deposit's day (CR3; 0: none). */
  goal: number;
}

export const DEFAULT_FORM: PlannerForm = {
  assets: [{ symbol: 'SPY', weight: 100, currency: 'USD', dividendYield: 0 }],
  useFx: true,
  fxSource: 'settings',
  deposits: [{ date: '2015-01-02', amount: 10_000, time: '' }],
  recurring: [{ start: '2015-02-01', amount: 1500, everyMonths: 1, count: 119, indexed: false }],
  end: '2025-01-02',
  fees: { deposit: 0, buy: 0, sell: 0, management: 0, monthly: 0 },
  taxes: {
    gains: P.gains_tax_pct,
    dividend: P.dividend_tax_pct,
    base: 'nominal',
    timing: 'end',
    rebalance: false,
    shield: false,
  },
  fill: { mode: 'close', granularity: 'medium', random: false },
  inflation: {
    mode: P.inflation_mode,
    mean: P.inflation_mean_pct,
    sd: P.inflation_sd_pct,
    persistence: P.inflation_persistence,
    random: false,
    scenario: DEFAULT_RATE_SCENARIO,
  },
  // Settings › Planner's, the backend's 2026 presets (a test checks them against its OpenAPI).
  vehicles: {
    on: false,
    study: {
      ceiling: P.study_fund.ceiling,
      management: P.study_fund.management_pct,
      deposit: P.study_fund.deposit_pct,
      gains: P.gains_tax_pct,
    },
    provident: {
      ceiling: P.provident_fund.ceiling,
      management: P.provident_fund.management_pct,
      deposit: P.provident_fund.deposit_pct,
      gains: P.gains_tax_pct,
    },
  },
  equity: false,
  rule: DEFAULT_RULE,
  goal: 0,
};

/** The seed of "draw at random": fixed, so a run can be repeated. */
const SEED = 1;
/** Deposit times are typed in Israel time. */
const DEPOSIT_TIME_ZONE = 'Asia/Jerusalem';

/** What the user confirmed the symbol is to the tax; without it the backend suggests. */
export const issuerOf = (symbol: string) => {
  const issuer = useIssuerStore.getState().issuers[symbol];
  return issuer === undefined ? {} : { issuer };
};

/** The API request of a form (rows without a ticker or an amount are left out). */
export function toRequest(form: PlannerForm): MarketRequest {
  return {
    assets: form.assets
      .filter((a) => a.symbol.trim() !== '')
      .map((a) => ({
        symbol: a.symbol.trim().toUpperCase(),
        weight: a.weight,
        currency: a.currency,
        dividend_yield_pct: a.dividendYield,
        withheld_abroad_pct: a.withheld ?? 0,
        ...issuerOf(a.symbol.trim().toUpperCase()),
      })),
    use_fx: form.useFx,
    ...fxField(form.fxSource),
    timezone: DEPOSIT_TIME_ZONE,
    deposits: form.deposits
      .filter((d) => d.date !== '' && d.amount > 0)
      .map((d) => ({ date: d.date, amount: d.amount, time: d.time === '' ? null : d.time })),
    recurring: form.recurring
      .filter((r) => r.start !== '' && r.amount > 0)
      .map((r) => ({
        start: r.start,
        amount: r.amount,
        every_months: r.everyMonths,
        count: r.count,
        indexed: r.indexed,
      })),
    end: form.end,
    fees: {
      deposit_pct: form.fees.deposit,
      buy_pct: form.fees.buy,
      sell_pct: form.fees.sell,
      management_pct: form.fees.management,
      monthly_fee: form.fees.monthly,
    },
    taxes: {
      gains_pct: form.taxes.gains,
      dividend_pct: form.taxes.dividend,
      base: form.taxes.base,
      timing: form.taxes.timing,
      // Rebalancing is a choice of the tax by year only.
      rebalance: form.taxes.timing === 'yearly' && form.taxes.rebalance,
      shield: form.taxes.shield,
      // What becomes of a loss has no field on a plan: Settings › Tax, as it is now (Withdraw
      // reads it whatever the timing).
      losses: useSettingsStore.getState().planner.losses,
    },
    fill: {
      mode: form.fill.mode,
      granularity: form.fill.granularity,
      seed: form.fill.random ? SEED : null,
    },
    inflation: inflationRequest(form.inflation),
  };
}

/** The Equity tab's plans as they are set, when the Market plan adds their sales (ES5), with
 *  Settings › Equity's CPI and the Market plan's own dollar source when it has one: one source a
 *  run (DEF9); a plan saved without one keeps the Equity tab's, so its numbers stay. */
export function equityOf(form: PlannerForm): EquityPlanRequest | null {
  if (!form.equity) return null;
  const cpi = useSettingsStore.getState().equity.assumed_cpi_pct;
  const plans = plansRequest(useEquityStore.getState(), new Date().getFullYear(), cpi);
  return typeof plans === 'string' ? null : { ...plans, ...fxField(form.fxSource) };
}

/** The Market tab's request: the plan, the savings vehicles beside it when they are on, and the
 *  Equity tab's plans when their sales are added (ES5). */
export function toMarketRequest(form: PlannerForm): MarketRequest {
  const terms = (t: VehicleTerms) => ({
    ceiling: t.ceiling,
    management_pct: t.management,
    deposit_pct: t.deposit,
    gains_pct: t.gains,
  });
  const { on, study, provident } = form.vehicles;
  return {
    ...toRequest(form),
    vehicles: on
      ? {
          study_fund: terms(study),
          provident_fund: terms(provident),
          study_nominal: useSettingsStore.getState().planner.study_nominal,
        }
      : null,
    equity: equityOf(form),
    ...ruleOf(form),
  };
}

/** The deposit rule and the glide path of the Market tab and Withdraw's plan (TY4); Compare's
 *  options keep their deposits as typed. Selling above the path is a choice of the tax by year. */
function ruleOf(form: PlannerForm): Pick<MarketRequest, 'deposit_rule' | 'glide'> {
  const r = form.rule;
  return {
    deposit_rule:
      r.kind === 'as_typed'
        ? null
        : {
            kind: r.kind,
            return_pct: r.returnPct,
            real: r.real,
            most_times: r.mostTimes,
            sell: r.sell && form.taxes.timing === 'yearly',
            fall_pct: r.fallPct,
            share_pct: r.sharePct,
            spread_pct: r.spreadPct,
            interest_tax_pct: r.interestTaxPct,
          },
    glide: r.glide
      ? {
          weights: form.assets
            .filter((a) => a.symbol.trim() !== '')
            .map((a) => a.glide ?? a.weight),
          steps: r.steps,
        }
      : null,
  };
}

/** The API's inflation: the index chosen, and the scenario that replaces it when it is on. */
export function inflationRequest(inflation: PlannerForm['inflation']): Inflation {
  const { scenario } = inflation;
  return {
    mode: inflation.mode,
    mean_pct: inflation.mean,
    sd_pct: inflation.sd,
    persistence: inflation.persistence,
    seed: inflation.random ? SEED : null,
    ...(scenario.on && {
      scenario:
        scenario.kind === 'period'
          ? { period: `${scenario.period}-01` }
          : {
              steps: [...scenario.steps]
                .sort((a, b) => a.month - b.month)
                .map((step) => ({
                  month: Math.round(step.month),
                  rate_pct: step.rate,
                  inflation_pct: step.inflation,
                })),
            },
    }),
  };
}

/**
 * The planner compares two to four options (TY7); each has a market form and an apartment form
 * of its own. The options compared are always the first ones, A to D (`slotsOf`).
 */
export type Slot = 'a' | 'b' | 'c' | 'd';
export const SLOTS: readonly Slot[] = ['a', 'b', 'c', 'd'];
export const slotsOf = (count: number) => SLOTS.slice(0, count);
/** The option shown beside the one on screen (`other`, Withdraw's second plan): A, or B for A. */
export const partnerOf = (slot: Slot): Slot => (slot === 'a' ? 'b' : 'a');
const parkedOf = (slot: Slot) => SLOTS.filter((x) => x !== slot && x !== partnerOf(slot));

/** Every option of a store that keeps one on screen, its partner beside it and two parked. */
export function collect<T>(slot: Slot, shown: T, other: T, parked: readonly T[]): Record<Slot, T> {
  const [c = 'c', d = 'd'] = parkedOf(slot);
  return { [c]: parked[0], [d]: parked[1], [partnerOf(slot)]: other, [slot]: shown } as Record<
    Slot,
    T
  >;
}

/** `collect`'s inverse: the registers that show `slot`. */
export function spread<T>(all: Record<Slot, T>, slot: Slot) {
  const [c = 'c', d = 'd'] = parkedOf(slot);
  return { shown: all[slot], other: all[partnerOf(slot)], parked: [all[c], all[d]] as [T, T] };
}

/** One value per option, A to D. */
export const perSlot = <T>(of: (slot: Slot) => T) =>
  Object.fromEntries(SLOTS.map((slot) => [slot, of(slot)])) as Record<Slot, T>;

/** What an option is made of in the comparison (its mix is always its own Market tab's). */
export interface OptionContents {
  /** It buys its Apartment tab's apartment. */
  home: boolean;
  /** It makes its own Market tab's deposits, on top of matching the other option. */
  deposits: boolean;
}

/** The Compare tab's own settings (percentages in %, dates as 'YYYY-MM-DD' or ''). */
export interface CompareSettings {
  /** Off an apartment's value in a forced sale. */
  discount: number;
  firstStart: string;
  lastStart: string;
  /** Months between two starts of the history study. */
  step: number;
  followRates: boolean;
  simulation: SimulationSettings;
  /** What counts as better, for the whole Planner: Compare's and Withdraw's (TY0). */
  objective: Objective;
  /** The two options whose pairwise studies Compare shows (TY7), x then y. */
  pair: [Slot, Slot];
}

/** An apartment owned on the first day of a withdrawal plan (percentages in %). */
export interface WithdrawHome {
  include: boolean;
  /** Its value on the first day. */
  value: number;
  growth: 'assumed' | 'index';
  growthPct: number;
  use: 'live' | 'rent_out';
  /** A month, in shekels of the first day. */
  rent: number;
  vacancy: number;
  rentTax: number;
  /** Of the value, a year. */
  maintenance: number;
  /** A year; follows the CPI. */
  insurance: number;
  /** What is left of its mortgage: one fixed-rate track. */
  loan: number;
  loanRate: number;
  loanYears: number;
  loanLinked: boolean;
  role: 'kept' | 'on_date' | 'when_empty';
  /** A sale on a date: the years from the start. */
  sellAfter: number;
  selling: number;
  earlyRepayment: number;
  betterment: 'single_home' | 'full';
  /** What it cost and when it was bought: 0 and '' when not given. */
  cost: number;
  bought: string;
}

const DEFAULT_WITHDRAW_HOME: WithdrawHome = {
  include: false,
  value: 2_000_000,
  growth: 'assumed',
  growthPct: 3,
  use: 'live',
  rent: 5_500,
  vacancy: 4,
  rentTax: 10,
  maintenance: 0.5,
  insurance: 1_500,
  loan: 0,
  loanRate: 4,
  loanYears: 15,
  loanLinked: false,
  role: 'kept',
  sellAfter: 5,
  selling: 2.4,
  earlyRepayment: 0,
  betterment: 'single_home',
  cost: 0,
  bought: '',
};

/** How a withdrawal plan is run on many realizations (percentages in %). */
export interface WithdrawMany extends WorldsChoice {
  /** The worlds' market: cut from the mix's history, or drawn from a model (TY6's methods). */
  method: WorldMethod;
  runs: number;
  seed: number;
  /** The block length of a bootstrap, in months. */
  block: number;
  /** A modelled market: its mean and volatility from the mix's history, not typed. */
  estimate: boolean;
  mean: number;
  sd: number;
  /** The share of the realizations the sustainable amount must last in. */
  sustain: number;
  /** Look for the smallest capital that lasts in that share (TY3; not from a plan). */
  solveCapital: boolean;
  /** The methods Model risk runs (TY11; an object: `sameKinds` reads no list). */
  risk: Record<RiskMethod, boolean>;
}

const DEFAULT_WITHDRAW_MANY: WithdrawMany = {
  ...DEFAULT_WORLDS,
  method: 'bootstrap',
  runs: P.worlds,
  seed: P.seed,
  block: P.block_months,
  estimate: true,
  mean: 5,
  sd: 15,
  sustain: 95,
  solveCapital: false,
  risk: Object.fromEntries(RISK_METHODS.map((m) => [m, true])) as Record<RiskMethod, boolean>,
};

/**
 * Both phases on every realization (M6): the Market tab's deposit years, then the withdrawals,
 * over every start of history and every world (percentages in %, money in shekels).
 */
export interface WithdrawRetire {
  on: boolean;
  /** The plan's ages: a study fund's 3-year lock, and an annuity untaxed from 60. */
  birth: string;
  /** A provident fund taken as a lump sum (taxed at any age) or an annuity (untaxed from 60). */
  provident: 'lump_sum' | 'annuity';
  /** From it a study fund unlocks 3 years after its first deposit, not 6. */
  retirementAge: number;
  /** Money on the plan's first day, in the plain account, and the share of it that is cost. */
  capital: number;
  costShare: number;
  /** The average day it was bought: its cost is linked from then ('': from the first day, CR4). */
  bought: string;
  /** A study fund's tax on all it gives before its lock. */
  early: number;
  /** The worlds of a simulation (the plan alone keeps its own number). */
  runs: number;
  /** Each world shifts the mix's mean by its uncertainty. */
  uncertain: boolean;
}

const DEFAULT_WITHDRAW_RETIRE: WithdrawRetire = {
  on: false,
  birth: '1980-01-01',
  provident: P.provident,
  retirementAge: P.retirement_age,
  capital: 0,
  costShare: 100,
  bought: '',
  early: P.early_study_tax_pct,
  runs: P.retire_worlds,
  uncertain: false,
};

/** A dated need, or money that comes in (TY3), in shekels of the first day. */
export interface WithdrawEvent {
  kind: 'spend' | 'inflow';
  amount: number;
  on: string;
  /** Again every so many years; 0: once. */
  every: number;
  label: string;
}

/** The needs (TY3): a pension from an age, a personal inflation, and dated events. The date of
 * birth is the tab's one, `retire.birth`. */
export interface WithdrawNeeds {
  /** Net a month, in shekels of the first day. */
  pension: number;
  pensionAge: number;
  /** A personal inflation above the CPI, % a year. */
  extra: number;
  events: WithdrawEvent[];
}

const DEFAULT_WITHDRAW_NEEDS: WithdrawNeeds = { pension: 0, pensionAge: 67, extra: 0, events: [] };

export const WITHDRAW_RULES = [
  'fixed',
  'percent',
  'target',
  'guardrails',
  'vpw',
  'dynamic',
] as const;

/** The Withdraw tab's inputs (percentages in %, money in shekels). */
export interface WithdrawSettings {
  /** A capital that is typed, or what the Market tab's plan accumulated (its lots known). */
  source: 'capital' | 'plan';
  /** The account grows as the Market tab's mix did, or by an assumed yearly return. */
  returns: 'mix' | 'assumed';
  /** The assumed yearly return, in %. */
  yearly: number;
  start: string;
  years: number;
  capital: number;
  /** The share of the capital that is cost; the rest is gain not yet taxed. */
  costShare: number;
  /** The average day it was bought: its cost is linked from then ('': from the first day, CR4). */
  bought: string;
  rule: (typeof WITHDRAW_RULES)[number];
  /** A fixed rule: net a month, in shekels of the first day. */
  amount: number;
  /** A fixed amount, and a target rule's amounts, rise with the CPI. */
  indexed: boolean;
  /** A percent rule: the share of the account sold a year. */
  percent: number;
  /** A target rule (TY1): the balance aimed at (0: the account's value on the first day). */
  target: number;
  /** A target rule: the least a month (below 0 asks for injections) and the most (0: none). */
  least: number;
  most: number;
  /** A target rule: the most injected a month, and the balance below which a month fails. */
  cap: number;
  floor: number;
  /** A target rule decides every month instead of once a year. */
  monthly: boolean;
  /** Guardrails (TY2): the initial rate, the rails either side, the cut or raise (all %), the
   * skip rule, and the last years with no cut. */
  rate: number;
  rail: number;
  step: number;
  skip: boolean;
  protect: number;
  /** VPW (TY2): the assumed real return (%), and the bequest in shekels of the first day. */
  realReturn: number;
  bequest: number;
  /** A percent with a floor and a ceiling (TY2): the most its real amount rises and falls, %. */
  rise: number;
  fall: number;
  needs: WithdrawNeeds;
  home: WithdrawHome;
  many: WithdrawMany;
  retire: WithdrawRetire;
}

export const DEFAULT_WITHDRAW: WithdrawSettings = {
  source: 'capital',
  returns: 'mix',
  yearly: 5,
  start: '2015-01-02',
  years: 10,
  capital: 1_000_000,
  costShare: 50,
  bought: '',
  rule: 'fixed',
  amount: 4_000,
  indexed: true,
  percent: 4,
  target: 0,
  least: 0,
  most: 0,
  cap: 0,
  floor: 0,
  monthly: false,
  rate: 5,
  rail: 20,
  step: 10,
  skip: true,
  protect: 15,
  realReturn: 3,
  bequest: 0,
  rise: 5,
  fall: 5,
  needs: DEFAULT_WITHDRAW_NEEDS,
  home: DEFAULT_WITHDRAW_HOME,
  many: DEFAULT_WITHDRAW_MANY,
  retire: DEFAULT_WITHDRAW_RETIRE,
};

const DEFAULT_CONTENTS: Record<Slot, OptionContents> = {
  a: { home: true, deposits: false },
  b: { home: false, deposits: false },
  c: { home: true, deposits: true },
  d: { home: false, deposits: true },
};
/** No option is A but A: a new option C or D starts as A's forms (TY7). */
const DEFAULT_SAME: Record<Slot, boolean> = { a: false, b: true, c: true, d: true };
const DEFAULT_COMPARE: CompareSettings = {
  discount: 10,
  firstStart: '',
  lastStart: '',
  step: 1,
  followRates: true,
  simulation: DEFAULT_SIMULATION,
  objective: { ...P.objective, goal: 0 },
  pair: ['a', 'b'],
};

/** An option's own forms, and the fields of each that follow Settings › Planner. */
export interface OptionForms {
  form: PlannerForm;
  withdraw: WithdrawSettings;
  follows: Pick<Follows, 'form' | 'withdraw'>;
}

interface PlannerData {
  /** How many options are compared: the first ones, A to D (two to four, TY7). */
  count: number;
  /**
   * Each option that is option A: it is built from A's forms, and its own are not read
   * (unticked, it has forms of its own). A never is.
   */
  same: Record<Slot, boolean>;
  /** The option the Market tab shows (never one that is the same as A). */
  slot: Slot;
  /** The form of the option on screen. */
  form: PlannerForm;
  /** The form of the option beside it (`partnerOf`): A, or B while A is on screen. */
  other: PlannerForm;
  /** The two other options, in the order A to D (`collect`). */
  parked: [OptionForms, OptionForms];
  contents: Record<Slot, OptionContents>;
  compare: CompareSettings;
  /** The Withdraw tab's settings of the option on screen, and of the one beside it. */
  withdraw: WithdrawSettings;
  withdrawOther: WithdrawSettings;
  /** Each form's fields that still follow Settings › Planner (DEF8, `plannerFollow.ts`). */
  follows: Follows;
}

interface PlannerState extends PlannerData {
  /** Counts the scenarios loaded: the tabs drop the results of the forms that were replaced. */
  loads: number;
  /** The option of the open question "replace it with option A?" (in both tabs: it is one). */
  joining: Slot | null;
  /** Replace part of the form on screen (the inflation is one for every option). */
  update: (changes: Partial<PlannerForm>) => void;
  /** Show another option's form (the apartment store swaps with it). */
  swap: (slot: Slot) => void;
  /** Overwrite an option's forms with option A's. */
  copyFromA: (slot: Slot) => void;
  setSame: (slot: Slot, same: boolean) => void;
  /** Compare two to four options; one more starts as option A (the option on screen stays). */
  setCount: (count: number) => void;
  /** The defaults, for the option on screen only. */
  reset: () => void;
  setContents: (slot: Slot, changes: Partial<OptionContents>) => void;
  setCompare: (changes: Partial<CompareSettings>) => void;
  setWithdraw: (changes: Partial<WithdrawSettings>) => void;
  /** A group of a form's fields follows Settings again (the default buttons). */
  refollow: (target: FollowTarget, group: readonly string[]) => void;
}

type Registers = Pick<
  PlannerData,
  'slot' | 'form' | 'other' | 'withdraw' | 'withdrawOther' | 'parked' | 'follows'
>;
export const formsOf = (s: Pick<PlannerData, 'slot' | 'form' | 'other' | 'parked'>) =>
  collect(
    s.slot,
    s.form,
    s.other,
    s.parked.map((o) => o.form),
  );
export const withdrawsOf = (
  s: Pick<PlannerData, 'slot' | 'withdraw' | 'withdrawOther' | 'parked'>,
) =>
  collect(
    s.slot,
    s.withdraw,
    s.withdrawOther,
    s.parked.map((o) => o.withdraw),
  );
/** Every option's forms and follows. */
export const optionsOf = (s: Registers): Record<Slot, OptionForms> =>
  collect(
    s.slot,
    {
      form: s.form,
      withdraw: s.withdraw,
      follows: { form: s.follows.form, withdraw: s.follows.withdraw },
    },
    {
      form: s.other,
      withdraw: s.withdrawOther,
      follows: { form: s.follows.other, withdraw: s.follows.withdrawOther },
    },
    s.parked,
  );
/** `optionsOf`'s inverse: the registers that show `slot`. */
export function placed(all: Record<Slot, OptionForms>, slot: Slot, compare: string[]): Registers {
  const { shown, other, parked } = spread(all, slot);
  return {
    slot,
    form: shown.form,
    other: other.form,
    withdraw: shown.withdraw,
    withdrawOther: other.withdraw,
    parked,
    follows: {
      form: shown.follows.form,
      other: other.follows.form,
      compare,
      withdraw: shown.follows.withdraw,
      withdrawOther: other.follows.withdraw,
    },
  };
}
/** The options as a comparison reads them: one that is the same as A is A's. */
export const linked = <T>(same: Record<Slot, boolean>, all: Record<Slot, T>): Record<Slot, T> =>
  perSlot((slot) => (same[slot] ? all.a : all[slot]));

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

/** `saved`'s fields where they are of the kind `defaults` has, the defaults elsewhere. */
export function sameKinds<T extends object>(defaults: T, saved: unknown): T {
  const from = isRecord(saved) ? saved : {};
  return Object.fromEntries(
    Object.entries(defaults).map(([key, value]) => [
      key,
      isRecord(value)
        ? sameKinds(value, from[key])
        : typeof from[key] === typeof value
          ? from[key]
          : value,
    ]),
  ) as T;
}

/** A market form as it was stored, or null for one of an older version or a damaged one. */
export function readForm(form: unknown): PlannerForm | null {
  const ok =
    isRecord(form) &&
    Array.isArray(form['assets']) &&
    Array.isArray(form['deposits']) &&
    Array.isArray(form['recurring']) &&
    (Object.keys(DEFAULT_FORM) as (keyof PlannerForm)[]).every(
      // A form saved before the savings vehicles (M5) or the Equity tab's sales (ES5) has
      // none: it loads with them off. One saved before DEF5 has no dollar source: null.
      // One saved before the deposit rules (TY4) buys its deposits as typed, and before the
      // goal (CR3) has none.
      (key) =>
        key in form ||
        key === 'vehicles' ||
        key === 'equity' ||
        key === 'fxSource' ||
        key === 'rule' ||
        key === 'goal',
    );
  if (!ok) return null;
  const read = form as unknown as PlannerForm;
  // A form saved before the rate scenario (M3) has none: it loads with the scenario off.
  const inflation = isRecord(form['inflation']) ? form['inflation'] : {};
  // One saved before the tax by year (M4) is taxed at the sale.
  const taxes = sameKinds(DEFAULT_FORM.taxes, form['taxes']);
  return {
    ...read,
    taxes: {
      ...taxes,
      base: ['nominal', 'real', 'currency', 'law'].includes(taxes.base) ? taxes.base : 'nominal',
      timing: taxes.timing === 'yearly' ? 'yearly' : 'end',
    },
    inflation: { ...read.inflation, scenario: readRateScenario(inflation['scenario']) },
    vehicles: readVehicles(form['vehicles']),
    equity: form['equity'] === true,
    fxSource: readFxChoice(form['fxSource']),
    rule: readRule(form['rule']),
    goal: typeof read.goal === 'number' && read.goal > 0 ? read.goal : 0,
  };
}

const RULE_KINDS: readonly DepositRuleForm['kind'][] = ['as_typed', 'value_averaging', 'dip'];

function readRule(stored: unknown): DepositRuleForm {
  const read = sameKinds(DEFAULT_RULE, stored);
  return RULE_KINDS.includes(read.kind) ? read : { ...read, kind: 'as_typed' };
}

/** The old default ceiling (M5, secondary sources): a form saved with it takes the official one. */
const OLD_PROVIDENT_CEILING = 83_641;

function readVehicles(stored: unknown): PlannerForm['vehicles'] {
  const read = sameKinds(DEFAULT_FORM.vehicles, stored);
  if (read.provident.ceiling !== OLD_PROVIDENT_CEILING) return read;
  return {
    ...read,
    provident: { ...read.provident, ceiling: DEFAULT_FORM.vehicles.provident.ceiling },
  };
}

const MONTH = /^\d{4}-\d{2}$/;

function readRateScenario(stored: unknown): RateScenarioForm {
  const read = sameKinds(DEFAULT_RATE_SCENARIO, stored);
  const from = isRecord(stored) ? stored['steps'] : undefined;
  const steps = Array.isArray(from)
    ? from
        .filter(isRecord)
        .map((step) => sameKinds(DEFAULT_RATE_SCENARIO.steps[0] as RateStep, step))
    : [];
  return {
    ...read,
    kind: read.kind === 'period' ? 'period' : 'steps',
    // The first step is the start (the form shows no month for it); the others come after it.
    steps:
      steps.length > 0
        ? steps.map((step, i) => ({ ...step, month: i === 0 ? 0 : Math.max(1, step.month) }))
        : DEFAULT_RATE_SCENARIO.steps,
    period: MONTH.test(read.period) ? read.period : DEFAULT_RATE_SCENARIO.period,
  };
}

export const readSlot = (slot: unknown): Slot =>
  SLOTS.includes(slot as Slot) ? (slot as Slot) : 'a';

/** A stored count of options; two before TY7. */
export const readCount = (count: unknown): number =>
  typeof count === 'number' && Number.isInteger(count) && count >= 2 && count <= 4 ? count : 2;

export function readContents(contents: unknown): Record<Slot, OptionContents> {
  const from = isRecord(contents) ? contents : {};
  return perSlot((slot) => sameKinds(DEFAULT_CONTENTS[slot], from[slot]));
}

/** Which options are A; stored before TY7: one switch, option B's. */
export function readSame(same: unknown): Record<Slot, boolean> {
  if (!isRecord(same)) return { ...DEFAULT_SAME, b: same !== false };
  return perSlot((slot) => slot !== 'a' && (typeof same[slot] === 'boolean' ? same[slot] : true));
}

/** A pair of two different options among the first `count`; A and B otherwise. */
export function readPair(pair: unknown, count: number): [Slot, Slot] {
  const ok =
    Array.isArray(pair) &&
    pair.length === 2 &&
    pair[0] !== pair[1] &&
    pair.every((slot) => slotsOf(count).includes(slot as Slot));
  return ok ? (pair as [Slot, Slot]) : ['a', 'b'];
}

export function readCompare(compare: unknown, count = 2): CompareSettings {
  const read = sameKinds(DEFAULT_COMPARE, compare);
  // Saved before TY0: the end value, the Planner's objective before it.
  const { goal } = read.objective;
  return {
    ...read,
    simulation: readWorlds(DEFAULT_SIMULATION, read.simulation),
    objective: { ...sanitizeObjective(read.objective), goal: goal >= 0 ? goal : 0 },
    // `sameKinds` reads no list.
    pair: readPair(isRecord(compare) ? compare['pair'] : undefined, count),
  };
}

/** ``read`` with each field that ``ok`` marks false put back to its default. */
function keepValid<T extends object>(defaults: T, read: T, ok: { [K in keyof T]?: boolean }): T {
  const bad = Object.entries(ok).filter(([, fine]) => fine === false);
  return { ...read, ...Object.fromEntries(bad.map(([key]) => [key, defaults[key as keyof T]])) };
}

const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** A stored simulation's method and TY6's choices: one the form could not show falls back. */
function readWorlds<T extends WorldsChoice & { method: WorldMethod }>(defaults: T, read: T): T {
  const ok: { [K in keyof WorldsChoice | 'method']?: boolean } = {
    method: WORLD_METHODS.includes(read.method),
    crisisStart: DATE.test(read.crisisStart),
    crisisMonths: read.crisisMonths >= 1 && read.crisisMonths <= 240,
  };
  return {
    ...keepValid(defaults, read, ok),
    family: keepValid(DEFAULT_WORLDS.family, read.family, {
      distribution: DISTRIBUTIONS.some((d) => d.id === read.family.distribution),
    }),
  };
}

/** The stored events the tab can show and send (`sameKinds` reads no list). */
function storedEvents(stored: unknown): WithdrawEvent[] {
  const needs = isRecord(stored) ? stored['needs'] : undefined;
  const events = isRecord(needs) ? needs['events'] : undefined;
  return Array.isArray(events) ? events.filter(isEvent).slice(0, 100) : [];
}

/** A stored event the tab can show and send. */
function isEvent(event: unknown): event is WithdrawEvent {
  return (
    isRecord(event) &&
    (event['kind'] === 'spend' || event['kind'] === 'inflow') &&
    typeof event['amount'] === 'number' &&
    event['amount'] > 0 &&
    event['amount'] <= 1e9 &&
    typeof event['on'] === 'string' &&
    DATE.test(event['on']) &&
    typeof event['every'] === 'number' &&
    Number.isInteger(event['every']) &&
    event['every'] >= 0 &&
    event['every'] <= 100 &&
    typeof event['label'] === 'string'
  );
}

/** Stored Withdraw settings; a field the tab could not show or send falls back to its default. */
export function readWithdraw(stored: unknown): WithdrawSettings {
  const read = sameKinds(DEFAULT_WITHDRAW, stored);
  const { home, many, retire, needs } = read;
  const ok: { [K in keyof WithdrawSettings]?: boolean } = {
    // Stored text, whatever its type says: only the tab's own choices pass.
    source: ['capital', 'plan'].includes(read.source),
    returns: ['mix', 'assumed'].includes(read.returns),
    rule: (WITHDRAW_RULES as readonly string[]).includes(read.rule),
    start: DATE.test(read.start),
    years: read.years >= 1 && read.years <= 100,
    capital: read.capital >= 0,
    costShare: read.costShare >= 0 && read.costShare <= 100,
    bought: read.bought === '' || DATE.test(read.bought),
    amount: read.amount > 0,
    percent: read.percent > 0 && read.percent <= 1200,
    target: read.target >= 0,
    least: Math.abs(read.least) <= 1e9,
    most: read.most >= 0 && read.most <= 1e9,
    cap: read.cap >= 0 && read.cap <= 1e9,
    floor: read.floor >= 0,
    rate: read.rate > 0 && read.rate <= 100,
    rail: read.rail >= 0 && read.rail <= 1000,
    step: read.step >= 0 && read.step < 100,
    protect: read.protect >= 0 && read.protect <= 100,
    realReturn: read.realReturn > -100 && read.realReturn <= 100,
    bequest: read.bequest >= 0 && read.bequest <= 1e9,
    rise: read.rise >= 0 && read.rise <= 1000,
    fall: read.fall >= 0 && read.fall <= 100,
  };
  return {
    ...keepValid(DEFAULT_WITHDRAW, read, ok),
    home: keepValid(DEFAULT_WITHDRAW_HOME, home, {
      growth: ['assumed', 'index'].includes(home.growth),
      use: ['live', 'rent_out'].includes(home.use),
      role: ['kept', 'on_date', 'when_empty'].includes(home.role),
      betterment: ['single_home', 'full'].includes(home.betterment),
      value: home.value > 0,
      loan: home.loan >= 0,
      loanYears: home.loanYears >= 1 && home.loanYears <= 50,
      sellAfter: home.sellAfter >= 1 && home.sellAfter <= 100,
      cost: home.cost >= 0,
      bought: home.bought === '' || DATE.test(home.bought),
    }),
    needs: {
      ...keepValid(DEFAULT_WITHDRAW_NEEDS, needs, {
        pension: needs.pension >= 0 && needs.pension <= 1e9,
        pensionAge: needs.pensionAge >= 0 && needs.pensionAge <= 120,
        extra: needs.extra >= -5 && needs.extra <= 20,
      }),
      events: storedEvents(stored),
    },
    many: keepValid(DEFAULT_WITHDRAW_MANY, readWorlds(DEFAULT_WITHDRAW_MANY, many), {
      runs: many.runs >= 10 && many.runs <= 5000,
      seed: many.seed >= 0,
      block: many.block >= 1 && many.block <= 120,
      mean: many.mean >= -50 && many.mean <= 100,
      sd: many.sd >= 0 && many.sd <= 200,
      sustain: many.sustain >= 50 && many.sustain <= 100,
    }),
    retire: keepValid(DEFAULT_WITHDRAW_RETIRE, retire, {
      birth: DATE.test(retire.birth),
      provident: ['lump_sum', 'annuity'].includes(retire.provident),
      retirementAge: retire.retirementAge >= 60 && retire.retirementAge <= 75,
      capital: retire.capital >= 0,
      costShare: retire.costShare >= 0 && retire.costShare <= 100,
      bought: retire.bought === '' || DATE.test(retire.bought),
      early: retire.early >= 0 && retire.early < 100,
      runs: retire.runs >= 10 && retire.runs <= 5000,
    }),
  };
}

/** A stored option of the two parked (TY7); absent before TY7: a copy of option A. */
function readParked(stored: unknown, a: OptionForms): OptionForms {
  const from = isRecord(stored) ? stored : {};
  const form = readForm(from['form']);
  if (form === null) return a;
  const withdraw = readWithdraw(from['withdraw']);
  const follows = isRecord(from['follows']) ? from['follows'] : {};
  return {
    form,
    withdraw,
    follows: {
      form: readFollowing(
        follows['form'],
        FORM_FIELDS,
        atDefault(form, FORM_FIELDS, P),
        from['form'],
      ),
      withdraw: readFollowing(
        follows['withdraw'],
        WITHDRAW_FIELDS,
        atDefault(withdraw, WITHDRAW_FIELDS, P),
        from['withdraw'],
      ),
    },
  };
}

/**
 * A stored state, each damaged part replaced by its default. One of before there were two
 * options (version 1: a form alone) becomes option A, with option B the same as it; one of
 * before TY7 compares its two options, C and D starting as A.
 */
export function sanitizePersisted(persisted: unknown): PlannerData {
  const from = isRecord(persisted) ? persisted : {};
  const count = readCount(from['count']);
  const same = readSame(from['same']);
  const stored = readSlot(from['slot']);
  const shown = readForm(from['form']) ?? DEFAULT_FORM;
  const typed = readWithdraw(from['withdraw']);
  const registers = {
    form: shown,
    other: 'other' in from ? (readForm(from['other']) ?? DEFAULT_FORM) : shown,
    withdraw: typed,
    // Stored before the two options had settings of their own: both get the one stored.
    withdrawOther: 'withdrawOther' in from ? readWithdraw(from['withdrawOther']) : typed,
  };
  // Stored before DEF8 (or fresh): the fields at their app default follow Settings; so do the
  // fields a form gained since it was stored (TY0's objective).
  const storedFollows = isRecord(from['follows']) ? from['follows'] : {};
  const compare = readCompare(from['compare'], count);
  const data = { ...registers, compare };
  const follows = Object.fromEntries(
    TARGETS.map((t) => [
      t,
      readFollowing(storedFollows[t], TABLES[t], atDefault(data[t], TABLES[t], P), from[t]),
    ]),
  ) as unknown as Follows;
  const parked = Array.isArray(from['parked']) ? (from['parked'] as unknown[]) : [];
  const shownOption = {
    form: registers.form,
    withdraw: registers.withdraw,
    follows: { form: follows.form, withdraw: follows.withdraw },
  };
  const beside = {
    form: registers.other,
    withdraw: registers.withdrawOther,
    follows: { form: follows.other, withdraw: follows.withdrawOther },
  };
  const a = stored === 'a' ? shownOption : beside;
  const options = collect(stored, shownOption, beside, [
    readParked(parked[0], a),
    readParked(parked[1], a),
  ]);
  // The option on screen is one of its own among those compared: option A otherwise.
  const slot = !same[stored] && slotsOf(count).includes(stored) ? stored : 'a';
  return {
    count,
    same,
    contents: readContents(from['contents']),
    compare,
    ...placed(options, slot, follows.compare),
  };
}

/** `s`'s forms with the fields that follow Settings at `p`'s values (the same objects when no
 *  value moves); the parked options' too. */
export function followed<S extends Pick<PlannerData, FollowTarget | 'follows' | 'parked'>>(
  s: S,
  p: PlannerSettings,
): S {
  let out = s;
  for (const t of TARGETS) {
    const next = withSettings(s[t], s.follows[t], TABLES[t], p);
    if (next !== s[t]) out = { ...out, [t]: next };
  }
  const parked = s.parked.map((o) => {
    const form = withSettings(o.form, o.follows.form, FORM_FIELDS, p);
    const withdraw = withSettings(o.withdraw, o.follows.withdraw, WITHDRAW_FIELDS, p);
    return form === o.form && withdraw === o.withdraw ? o : { ...o, form, withdraw };
  });
  if (parked.some((o, i) => o !== s.parked[i])) out = { ...out, parked };
  return out;
}

/** Every option with the planner's one inflation; the fields it changed stop following. */
function withInflation(all: Record<Slot, OptionForms>, inflation: PlannerForm['inflation']) {
  return perSlot((slot) => {
    const o = all[slot];
    const form = { ...o.form, inflation };
    return {
      ...o,
      form,
      follows: { ...o.follows, form: stillFollowing(o.form, form, o.follows.form) },
    };
  });
}

/** The fields of `target` an edit from `before` to `after` changed stop following. */
const kept = (s: PlannerData, target: FollowTarget, after: unknown): string[] =>
  stillFollowing(s[target], after, s.follows[target]);

const settingsNow = () => useSettingsStore.getState().planner;
/** A new Market form: it adds the Equity tab's sales when Settings › Equity says so (DEF9). */
const newForm = (): PlannerForm => ({
  ...DEFAULT_FORM,
  equity: useSettingsStore.getState().equity.add_to_market,
});

export const usePlannerStore = create<PlannerState>()(
  persist(
    (set) => ({
      ...sanitizePersisted(null),
      loads: 0,
      joining: null,
      update: (changes) => {
        set((s) => {
          // A form's first edit takes Settings' dollar source as its own.
          const form = { ...s.form, ...changes, fxSource: fxNow(s.form.fxSource) };
          const mine = { ...s.follows, form: kept(s, 'form', form) };
          const next = { ...s, form, follows: mine };
          if (!changes.inflation) return next;
          return placed(
            withInflation(optionsOf(next), changes.inflation),
            s.slot,
            s.follows.compare,
          );
        });
      },
      swap: (slot) => {
        set((s) => (s.slot === slot ? s : placed(optionsOf(s), slot, s.follows.compare)));
      },
      copyFromA: (slot) => {
        set((s) => {
          const all = optionsOf(s);
          return placed({ ...all, [slot]: all.a }, s.slot, s.follows.compare);
        });
      },
      setSame: (slot, same) => {
        set((s) => ({ same: { ...s.same, [slot]: slot !== 'a' && same } }));
      },
      setCount: (count) => {
        set((s) => {
          const added = slotsOf(count).filter((slot) => !slotsOf(s.count).includes(slot));
          return {
            count,
            same: { ...s.same, ...Object.fromEntries(added.map((slot) => [slot, true])) },
            contents: {
              ...s.contents,
              ...Object.fromEntries(added.map((slot) => [slot, DEFAULT_CONTENTS[slot]])),
            },
            compare: { ...s.compare, pair: readPair(s.compare.pair, count) },
          };
        });
      },
      reset: () => {
        // The inflation is one for every option, so it goes back to its default in all; the
        // reset fields follow Settings again.
        set((s) => {
          const inflation = Object.keys(TABLES.form).filter((p) => p.startsWith('inflation.'));
          const all = optionsOf(s);
          const options = perSlot((slot) => {
            const o = all[slot];
            return slot === s.slot
              ? { ...o, form: newForm(), follows: { ...o.follows, form: Object.keys(TABLES.form) } }
              : {
                  ...o,
                  form: { ...o.form, inflation: DEFAULT_FORM.inflation },
                  follows: { ...o.follows, form: [...new Set([...o.follows.form, ...inflation])] },
                };
          });
          return followed({ ...s, ...placed(options, s.slot, s.follows.compare) }, settingsNow());
        });
      },
      setContents: (slot, changes) => {
        set((s) => ({ contents: { ...s.contents, [slot]: { ...s.contents[slot], ...changes } } }));
      },
      setCompare: (changes) => {
        set((s) => {
          const compare = { ...s.compare, ...changes };
          return { compare, follows: { ...s.follows, compare: kept(s, 'compare', compare) } };
        });
      },
      setWithdraw: (changes) => {
        // Editing the plan's withdrawals is editing the plan: its dollar source is its own now.
        set((s) => {
          const withdraw = { ...s.withdraw, ...changes };
          return {
            withdraw,
            form: { ...s.form, fxSource: fxNow(s.form.fxSource) },
            follows: { ...s.follows, withdraw: kept(s, 'withdraw', withdraw) },
          };
        });
      },
      refollow: (target, group) => {
        set((s) => {
          const follows = {
            ...s.follows,
            [target]: [...new Set([...s.follows[target], ...group])],
          };
          // The inflation is one for every option: the others follow it too.
          const inflation =
            target === 'form' ? group.filter((p) => p.startsWith('inflation.')) : [];
          const all = optionsOf({ ...s, follows });
          const options = perSlot((slot) => {
            const o = all[slot];
            const form = [...new Set([...o.follows.form, ...inflation])];
            return { ...o, follows: { ...o.follows, form } };
          });
          return followed({ ...s, ...placed(options, s.slot, follows.compare) }, settingsNow());
        });
      },
    }),
    {
      name: 'chartlab.planner',
      // 3 (DEF8): the fields that follow Settings › Planner. 4 (TY7): options C and D.
      version: 4,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({
        count: s.count,
        same: s.same,
        slot: s.slot,
        form: s.form,
        other: s.other,
        parked: s.parked,
        contents: s.contents,
        compare: s.compare,
        withdraw: s.withdraw,
        withdrawOther: s.withdrawOther,
        follows: s.follows,
      }),
      migrate: (persisted) => sanitizePersisted(persisted),
      merge: (persisted, current) =>
        followed(
          {
            ...current,
            ...sanitizePersisted(persisted),
            // Nothing stored: a new plan.
            ...(!isRecord(persisted) && {
              form: newForm(),
              other: newForm(),
              parked: current.parked.map((o) => ({ ...o, form: newForm() })) as [
                OptionForms,
                OptionForms,
              ],
            }),
          },
          settingsNow(),
        ),
    },
  ),
);

// Settings › Planner moves the fields that follow it, from the first render on.
usePlannerStore.setState((s) => followed(s, settingsNow()));
useSettingsStore.subscribe((now, before) => {
  if (JSON.stringify(now.planner) === JSON.stringify(before.planner)) return;
  // Another window may have typed a plan since: this one's older copy is not written over it.
  takeNewest(usePlannerStore);
  usePlannerStore.setState((s) => followed(s, now.planner));
});
