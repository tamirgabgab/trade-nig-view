import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import type { RiskDefaults } from '../api/settings.ts';
import type { SetupDefaults } from '../api/setupHistory.ts';
import { sanitizeSetupDefaults } from '../components/setupHistoryView.ts';
import { sanitizeExitDefaults, type ExitDefaults } from '../components/exitRulesView.ts';
import { VAR_LEVEL_CHOICES } from './calcSettings.ts';

/** The user's own defaults, one entry a form (DEF0, ADR 0119); null = the app's default. */
export interface MyDefaults {
  risk: RiskDefaults | null;
  /** The Trade plan's History tab (DT1): its setup and costs. */
  setup_history: SetupDefaults | null;
  /** The Trade plan's exit form (DT3): its stop rule and numbers. */
  exits: ExitDefaults | null;
  /** The Trade plan's Account and Risk % (DEF6). */
  trade_plan: TradePlanDefaults | null;
}

export interface TradePlanDefaults {
  account: number;
  risk_pct: number;
}

/** The app's Account and Risk % of a new Trade plan. */
export const TRADE_PLAN_DEFAULTS: TradePlanDefaults = { account: 10_000, risk_pct: 1 };

export const NO_DEFAULTS: MyDefaults = {
  risk: null,
  setup_history: null,
  exits: null,
  trade_plan: null,
};

function sanitizeRisk(v: unknown): RiskDefaults | null {
  if (!isRecord(v)) return null;
  const { position, side, level } = v;
  if (typeof position !== 'number' || !(position > 0) || position > 1e12) return null;
  if (side !== 'long' && side !== 'short') return null;
  if (typeof level !== 'number' || !VAR_LEVEL_CHOICES.some((c) => c === level)) return null;
  return { position, side, level };
}

/** Only well-formed entries survive (from storage, the server or an imported file). */
export function sanitizeMyDefaults(v: unknown): MyDefaults {
  const r = isRecord(v) ? v : {};
  return {
    risk: sanitizeRisk(r['risk']),
    setup_history: sanitizeSetupDefaults(r['setup_history']),
    exits: sanitizeExitDefaults(r['exits']),
    trade_plan: sanitizeTradePlan(r['trade_plan']),
  };
}

function sanitizeTradePlan(v: unknown): TradePlanDefaults | null {
  if (!isRecord(v)) return null;
  const { account, risk_pct } = v;
  if (typeof account !== 'number' || !(account > 0) || account > 1e12) return null;
  if (typeof risk_pct !== 'number' || !(risk_pct > 0) || risk_pct > 100) return null;
  return { account, risk_pct };
}

interface MyDefaultsState extends MyDefaults {
  /** Save one form's values as my default, or forget them (null). */
  save: <K extends keyof MyDefaults>(form: K, values: MyDefaults[K]) => void;
}

/** The local copy of my defaults; the settings document in `app.db` is their home
 *  (`settingsSync`). */
export const useMyDefaults = create<MyDefaultsState>()(
  persist(
    (set) => ({
      ...NO_DEFAULTS,
      save: (form, values) => {
        set({ [form]: values });
      },
    }),
    {
      name: 'chartlab.myDefaults',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s): MyDefaults => sanitizeMyDefaults(s),
      merge: (persisted, current) => ({ ...current, ...sanitizeMyDefaults(persisted) }),
    },
  ),
);
