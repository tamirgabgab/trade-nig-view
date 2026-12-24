import { isRecord, type Schemas } from '../api/client.ts';
import type { BoughtBack, PortfolioSettings } from './portfolioSettings.ts';

/**
 * Settings › Tax (RM0, ADR 0216): what a tax year does with its losses, in the real portfolio's tax
 * by year and in a plan taxed every year. The rules are kept in the Planner's part of the document,
 * beside the two tax rates; the capital gain's base is the Portfolio's.
 */
export type LossRules = Required<Schemas['LossSettings']>;
export type LossMode = 'strict' | 'law' | 'lenient' | 'custom';

const law: LossRules = {
  set_off: true,
  foreign_first: true,
  dividends: true,
  funds: false,
  carry: true,
  pro_rata_credit: false,
};

/** The backend's `capital_gains.LAW`, `STRICT` and `LENIENT`. */
export const LOSS_MODES: Record<Exclude<LossMode, 'custom'>, LossRules> = {
  strict: { ...law, dividends: false, carry: false },
  law,
  lenient: { ...law, foreign_first: false, funds: true },
};
export const LOSS_DEFAULTS = LOSS_MODES.law;
const KEYS = Object.keys(LOSS_DEFAULTS) as (keyof LossRules)[];

export const LOSS_NAMES: Record<LossMode, string> = {
  strict: 'Strict',
  law: 'By the law',
  lenient: 'Lenient',
  custom: 'Custom',
};

/** The mode a set of rules is; with no set-off at all it is the strictest, whatever the rest. */
export function lossMode(rules: LossRules): LossMode {
  if (!rules.set_off) return 'strict';
  // Two of the rules are about the dividends' tax alone.
  const live = rules.dividends ? rules : { ...rules, funds: false, pro_rata_credit: false };
  const modes = Object.keys(LOSS_MODES) as (keyof typeof LOSS_MODES)[];
  return modes.find((m) => KEYS.every((k) => LOSS_MODES[m][k] === live[k])) ?? 'custom';
}

const BOUGHT_BACK_OF: Record<LossMode, BoughtBack> = {
  strict: 'exclude',
  law: 'mark',
  lenient: 'count',
  custom: 'mark',
};

/** What a loss bought back is to the tax: the user's pick, or the mode's (`bought_back.rule_of`). */
export const boughtBack = (portfolio: PortfolioSettings, rules: LossRules): BoughtBack =>
  portfolio.bought_back ?? BOUGHT_BACK_OF[lossMode(rules)];

export function sanitizeLosses(raw: unknown): LossRules {
  const r = isRecord(raw) ? raw : {};
  const pick = (k: keyof LossRules) => {
    const v = r[k];
    return typeof v === 'boolean' ? v : LOSS_DEFAULTS[k];
  };
  return Object.fromEntries(KEYS.map((k) => [k, pick(k)])) as unknown as LossRules;
}

/** What the rules do, in a sentence (the Planner's own note says the same, `losses_note`). */
export function lossesSentence(rules: LossRules): string {
  if (!rules.set_off) return 'Every gain is taxed whole: no loss is counted.';
  const parts = ["A year's losses are set against its gains"];
  if (rules.foreign_first) {
    parts.push('one from abroad first against gains and dividends from abroad');
  }
  if (rules.dividends) {
    const paid = rules.funds ? "dividends and Israeli funds' payouts" : 'dividends';
    const credit = rules.pro_rata_credit ? ', foreign tax credited only on what is left' : '';
    parts.push(`then against its ${paid} taxed in Israel (their tax comes back${credit})`);
  }
  parts.push(rules.carry ? 'and the rest is carried forward only' : 'and the rest is not counted');
  return `${parts.join(', ')}.`;
}
