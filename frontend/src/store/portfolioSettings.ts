import { isRecord, type Schemas } from '../api/client.ts';
import type { Sort } from '../components/columns.ts';

/**
 * Settings › Portfolio (XY14 and XY15, ADR 0194): the real portfolio's smallest trade and the
 * largest fee share a planned trade may pay, the VaR's level and the warnings' thresholds; and,
 * shown in Settings › Tax, the capital gain's base (by the law or nominal), each year's income for
 * the surtax (TX5), the tax on interest from cash (RM11), what a loss bought back is to the tax and
 * within how many days, the smallest saving of the year-end list (RM2), the losses the half-year advance counts and the days Today
 * reminds of its report before (RM3); and the rules that speak when crossed (RM4, ADR 0228), with
 * their band, Telegram and the days a typed balance or price holds; and the months until a thesis
 * is due a look (RM9); and what Now, or wait takes for the later sale (TX3). Every number is a
 * percent but the shekels, the days and the months.
 * `holdings` is no control of Settings: the view, the columns and the sort of Holdings, picked on the page
 * (QW4); nor is `report_parts`, ticked in the monthly report's dialog (DH8).
 */
export type PortfolioSettings = Omit<Required<Schemas['PortfolioSettings']>, 'holdings'> & {
  holdings: HoldingsView;
};
export type HoldingSort = Sort<Schemas['HoldingSort']['column']>;
export type HoldingColumn = Exclude<HoldingSort['column'], 'symbol' | 'account'>;
export interface HoldingsView {
  columns: HoldingColumn[];
  sort: HoldingSort | null;
  view: 'table' | 'map';
}
export type TaxBase = PortfolioSettings['tax_base'];
export type BoughtBack = NonNullable<PortfolioSettings['bought_back']>;
export type AdvanceLosses = PortfolioSettings['advance_losses'];
export type BankYear = PortfolioSettings['bank_year'];
export type ReportPart = PortfolioSettings['report_parts'][number];
export type GuardRule = PortfolioSettings['guard_rules'][number];
/** Empty until typed: then today's own is used (the Bank of Israel's rate). */
type MayBeEmpty = 'wait_rate_pct';
/** A year's income besides the portfolio, in shekels, by the year. */
export type Incomes = PortfolioSettings['incomes_ils'];
type Numeric = Exclude<
  keyof PortfolioSettings,
  | 'tax_base'
  | 'bought_back'
  | 'advance_losses'
  | 'bank_year'
  | 'guard_rules'
  | 'guard_telegram'
  | 'holdings'
  | 'incomes_ils'
  | 'report_parts'
  | MayBeEmpty
>;

/** The portfolio's rules by their names, in the order they are shown. */
export const GUARD_RULES: Readonly<Record<GuardRule, string>> = {
  holding: 'Largest holding',
  currency: 'Largest currency',
  sector: 'Largest sector',
  var_share: 'Largest share of the VaR (Normal)',
  top5: 'The five largest together',
  drift: 'Farthest from its target',
  us_assets: 'US assets',
  health: 'Ledger health',
};
export const GUARD_RULE_IDS = Object.keys(GUARD_RULES) as GuardRule[];

/** Every column of Holdings beside the symbol, in the table's order, by its header. */
export const HOLDING_COLUMNS: Readonly<Record<HoldingColumn, string>> = {
  units: 'Units',
  price: 'Price',
  day: 'Day',
  value: 'Value (₪)',
  weight: 'Weight',
  gain: 'Gain (₪)',
  gain_pct: 'Gain %',
  average_cost: 'Average cost',
  cost: 'Cost',
  average_cost_ils: 'Average cost (₪)',
  cost_ils: 'Cost (₪)',
  lots: 'Lots',
  tax: 'Tax if sold (₪)',
};
export const HOLDING_COLUMN_IDS = Object.keys(HOLDING_COLUMNS) as HoldingColumn[];

/** The monthly report's parts (DH8), in their order on paper. */
export const REPORT_PARTS: Readonly<Record<ReportPart, string>> = {
  summary: 'Summary',
  chart: 'Chart of the value',
  worth: 'Net worth',
  goals: 'Goals',
  holdings: 'Holdings',
  transactions: 'Transactions',
};
export const REPORT_PART_IDS = Object.keys(REPORT_PARTS) as ReportPart[];

export const PORTFOLIO_DEFAULTS: PortfolioSettings = {
  min_trade_ils: 1000,
  max_fee_pct: 1,
  tax_base: 'law',
  incomes_ils: {},
  interest_usd_tax_pct: 25,
  interest_ils_tax_pct: 15,
  bought_back: null,
  bought_back_days: 7,
  min_saving_ils: 100,
  max_wait_days: 365,
  wait_rate_pct: null,
  wait_inflation_pct: 0,
  advance_losses: 'guidance',
  bank_year: 'unknown',
  advance_remind_days: 30,
  var_level_pct: 95,
  warn_holding_pct: 20,
  warn_currency_pct: 70,
  warn_sector_pct: 40,
  warn_var_share_pct: 30,
  warn_top5_pct: 60,
  warn_drift_pct: 5,
  guard_rules: ['holding', 'us_assets', 'health'],
  guard_band_pct: 1,
  guard_telegram: false,
  typed_days: 90,
  thesis_months: 12,
  goal_odds_pct: 80,
  goal_real_pct: 3,
  holdings: {
    columns: ['units', 'price', 'day', 'value', 'weight', 'gain', 'gain_pct'],
    sort: null,
    view: 'table',
  },
  report_parts: REPORT_PART_IDS,
};

/** Each number's range (the backend's), the least excluded where `ABOVE` says. */
export const PORTFOLIO_RANGES: Record<Numeric | MayBeEmpty, readonly [number, number]> = {
  min_trade_ils: [0, 10_000_000],
  max_fee_pct: [0, 100],
  interest_usd_tax_pct: [0, 100],
  interest_ils_tax_pct: [0, 100],
  bought_back_days: [0, 60],
  min_saving_ils: [0, 1_000_000],
  max_wait_days: [1, 365],
  wait_rate_pct: [0, 100],
  wait_inflation_pct: [-20, 100],
  advance_remind_days: [0, 90],
  var_level_pct: [80, 99.9],
  warn_holding_pct: [0, 100],
  warn_currency_pct: [0, 100],
  warn_sector_pct: [0, 100],
  warn_var_share_pct: [0, 100],
  warn_top5_pct: [0, 100],
  warn_drift_pct: [0, 100],
  guard_band_pct: [0, 20],
  typed_days: [1, 3650],
  thesis_months: [1, 120],
  goal_odds_pct: [50, 99],
  goal_real_pct: [0, 20],
};
/** The first year the tax tables have (the backend's `income_tax.FIRST_YEAR`). */
export const FIRST_INCOME_YEAR = 2022;
export const INCOME_RANGE = [0, 1_000_000_000] as const;
export const ABOVE = new Set<Numeric | MayBeEmpty>([
  'max_fee_pct',
  'warn_holding_pct',
  'warn_currency_pct',
  'warn_sector_pct',
  'warn_var_share_pct',
  'warn_top5_pct',
  'warn_drift_pct',
]);

export const TAX_BASES: readonly (readonly [TaxBase, string])[] = [
  ['law', 'By the law (the CPI or the dollar)'],
  ['nominal', 'Nominal'],
];

/** What a loss is to the tax when its symbol was bought again near the sale (RM2). */
export const BOUGHT_BACK: readonly (readonly [BoughtBack, string])[] = [
  ['count', 'Counted as any other'],
  ['mark', 'Counted, and marked “At risk”'],
  ['exclude', 'Not counted'],
];

/** The losses the half-year advance counts (RM3). */
export const ADVANCE_LOSSES: readonly (readonly [AdvanceLosses, string])[] = [
  ['guidance', 'By the guidance: losses not used yet'],
  ['lenient', 'Lenient: also of accounts with tax withheld'],
  ['strict', 'Strict: the same half-year’s only'],
];

/** What the bank counts a sale of the year's last days by (TX1): dates and warnings only. */
export const BANK_YEARS: readonly (readonly [BankYear, string])[] = [
  ['unknown', 'Not known'],
  ['trade', 'The day of the trade'],
  ['settlement', 'The day it settles'],
];

/** The numbers with no fraction. */
export const WHOLE = new Set<Numeric | MayBeEmpty>([
  'bought_back_days',
  'max_wait_days',
  'advance_remind_days',
  'typed_days',
  'thesis_months',
]);

function ranged(key: Numeric | MayBeEmpty, v: unknown): number | null {
  const [lo, hi] = PORTFOLIO_RANGES[key];
  const ok =
    typeof v === 'number' &&
    Number.isFinite(v) &&
    v <= hi &&
    (ABOVE.has(key) ? v > lo : v >= lo) &&
    (!WHOLE.has(key) || Number.isInteger(v));
  return ok ? v : PORTFOLIO_DEFAULTS[key];
}

function sanitizeIncomes(raw: unknown): Incomes {
  const [lo, hi] = INCOME_RANGE;
  return Object.fromEntries(
    Object.entries(isRecord(raw) ? raw : {}).filter(
      (row): row is [string, number] =>
        /^\d{4}$/.test(row[0]) &&
        Number(row[0]) >= FIRST_INCOME_YEAR &&
        Number(row[0]) <= 2100 &&
        typeof row[1] === 'number' &&
        row[1] >= lo &&
        row[1] <= hi,
    ),
  );
}

/** The year whose income `year` is counted with: the last one typed up to it; null before it. */
export function incomeYear(incomes: Incomes, year: number): number | null {
  const typed = Object.keys(incomes)
    .map(Number)
    .filter((y) => y <= year);
  return typed.length > 0 ? Math.max(...typed) : null;
}

function sanitizeHoldings(raw: unknown): HoldingsView {
  if (!isRecord(raw)) return PORTFOLIO_DEFAULTS.holdings;
  const { columns, sort, view } = raw;
  const by = isRecord(sort)
    ? (['symbol', 'account', ...HOLDING_COLUMN_IDS] as const).find((c) => c === sort['column'])
    : undefined;
  return {
    columns: Array.isArray(columns)
      ? HOLDING_COLUMN_IDS.filter((c) => columns.includes(c))
      : PORTFOLIO_DEFAULTS.holdings.columns,
    sort:
      by === undefined
        ? null
        : { column: by, descending: isRecord(sort) && sort['descending'] === true },
    view: view === 'map' ? 'map' : 'table',
  };
}

export function sanitizePortfolio(raw: unknown): PortfolioSettings {
  const r = isRecord(raw) ? raw : {};
  const numbers = Object.fromEntries(
    (Object.keys(PORTFOLIO_RANGES) as (Numeric | MayBeEmpty)[]).map((k) => [k, ranged(k, r[k])]),
  ) as Record<Numeric, number> & Record<MayBeEmpty, number | null>;
  const rules = r['guard_rules'];
  const parts = r['report_parts'];
  return {
    ...numbers,
    incomes_ils: sanitizeIncomes(r['incomes_ils']),
    tax_base: TAX_BASES.find(([id]) => id === r['tax_base'])?.[0] ?? PORTFOLIO_DEFAULTS.tax_base,
    bought_back: BOUGHT_BACK.find(([id]) => id === r['bought_back'])?.[0] ?? null,
    advance_losses:
      ADVANCE_LOSSES.find(([id]) => id === r['advance_losses'])?.[0] ??
      PORTFOLIO_DEFAULTS.advance_losses,
    bank_year:
      BANK_YEARS.find(([id]) => id === r['bank_year'])?.[0] ?? PORTFOLIO_DEFAULTS.bank_year,
    guard_rules: Array.isArray(rules)
      ? GUARD_RULE_IDS.filter((id) => rules.includes(id))
      : PORTFOLIO_DEFAULTS.guard_rules,
    guard_telegram: r['guard_telegram'] === true,
    holdings: sanitizeHoldings(r['holdings']),
    report_parts: Array.isArray(parts)
      ? REPORT_PART_IDS.filter((id) => parts.includes(id))
      : PORTFOLIO_DEFAULTS.report_parts,
  };
}
