import { isRecord, type Schemas } from '../api/client.ts';

/**
 * Settings › Portfolio (XY14 and XY15, ADR 0194): the real portfolio's smallest trade and the
 * largest fee share a planned trade may pay, the VaR's level and the warnings' thresholds; and,
 * shown in Settings › Tax, the capital gain's base (by the law or nominal), the yearly income for
 * the surtax, what a loss bought back is to the tax and within how many days, the smallest
 * saving of the year-end list (RM2), the losses the half-year advance counts and the days Today
 * reminds of its report before (RM3). Every number is a percent but the shekels and the days.
 */
export type PortfolioSettings = Required<Schemas['PortfolioSettings']>;
export type TaxBase = PortfolioSettings['tax_base'];
export type BoughtBack = NonNullable<PortfolioSettings['bought_back']>;
export type AdvanceLosses = PortfolioSettings['advance_losses'];
type Numeric = Exclude<keyof PortfolioSettings, 'tax_base' | 'bought_back' | 'advance_losses'>;

export const PORTFOLIO_DEFAULTS: PortfolioSettings = {
  min_trade_ils: 1000,
  max_fee_pct: 1,
  tax_base: 'law',
  yearly_income_ils: 0,
  bought_back: null,
  bought_back_days: 7,
  min_saving_ils: 100,
  advance_losses: 'guidance',
  advance_remind_days: 30,
  var_level_pct: 95,
  warn_holding_pct: 20,
  warn_currency_pct: 70,
  warn_sector_pct: 40,
  warn_var_share_pct: 30,
  warn_top5_pct: 60,
};

/** Each number's range (the backend's), the least excluded where `ABOVE` says. */
export const PORTFOLIO_RANGES: Record<Numeric, readonly [number, number]> = {
  min_trade_ils: [0, 10_000_000],
  max_fee_pct: [0, 100],
  yearly_income_ils: [0, 1_000_000_000],
  bought_back_days: [0, 60],
  min_saving_ils: [0, 1_000_000],
  advance_remind_days: [0, 90],
  var_level_pct: [80, 99.9],
  warn_holding_pct: [0, 100],
  warn_currency_pct: [0, 100],
  warn_sector_pct: [0, 100],
  warn_var_share_pct: [0, 100],
  warn_top5_pct: [0, 100],
};
export const ABOVE = new Set<Numeric>([
  'max_fee_pct',
  'warn_holding_pct',
  'warn_currency_pct',
  'warn_sector_pct',
  'warn_var_share_pct',
  'warn_top5_pct',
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

/** The numbers with no fraction. */
const WHOLE = new Set<Numeric>(['bought_back_days', 'advance_remind_days']);

function ranged(key: Numeric, v: unknown): number {
  const [lo, hi] = PORTFOLIO_RANGES[key];
  const ok =
    typeof v === 'number' &&
    Number.isFinite(v) &&
    v <= hi &&
    (ABOVE.has(key) ? v > lo : v >= lo) &&
    (!WHOLE.has(key) || Number.isInteger(v));
  return ok ? v : PORTFOLIO_DEFAULTS[key];
}

export function sanitizePortfolio(raw: unknown): PortfolioSettings {
  const r = isRecord(raw) ? raw : {};
  const numbers = Object.fromEntries(
    (Object.keys(PORTFOLIO_RANGES) as Numeric[]).map((k) => [k, ranged(k, r[k])]),
  ) as Record<Numeric, number>;
  return {
    ...numbers,
    tax_base: TAX_BASES.find(([id]) => id === r['tax_base'])?.[0] ?? PORTFOLIO_DEFAULTS.tax_base,
    bought_back: BOUGHT_BACK.find(([id]) => id === r['bought_back'])?.[0] ?? null,
    advance_losses:
      ADVANCE_LOSSES.find(([id]) => id === r['advance_losses'])?.[0] ??
      PORTFOLIO_DEFAULTS.advance_losses,
  };
}
