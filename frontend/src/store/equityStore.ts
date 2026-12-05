import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

export type EquityKind = 'espp' | 'rsu';

export interface EquityData {
  /** The employer's ESPP and RSU stocks (a symbol id), or null: one each, maybe the same. */
  espp: string | null;
  rsu: string | null;
  /** The gross monthly salary, taken as the taxable income (no pension, ES1), ₪. */
  salary: number;
  /** Its yearly growth, %. */
  growthPct: number;
  /** Credit points. */
  points: number;
}

interface EquityState extends EquityData {
  setStock: (kind: EquityKind, symbol: string | null) => void;
  update: (changes: Partial<Pick<EquityData, 'salary' | 'growthPct' | 'points'>>) => void;
}

/** The fields' bounds: a month's salary ₪, its growth %, credit points. */
export const SALARY_MAX = 10_000_000;
export const GROWTH_MIN = -50;
export const GROWTH_MAX = 100;
export const POINTS_MAX = 20;

export const EQUITY_DEFAULTS: EquityData = {
  espp: null,
  rsu: null,
  salary: 0,
  growthPct: 0,
  points: 2.25,
};

/** What a stored value holds where it is of the right kind, the defaults elsewhere. */
export function readEquity(persisted: unknown): EquityData {
  const from = isRecord(persisted) ? persisted : {};
  const stock = (value: unknown) => (typeof value === 'string' && value !== '' ? value : null);
  // The fields' own bounds (PlannerEquity), so a stored value never asks what a field refuses.
  const number = (value: unknown, fallback: number, min: number, max: number) =>
    typeof value === 'number' && value >= min && value <= max ? value : fallback;
  return {
    espp: stock(from['espp']),
    rsu: stock(from['rsu']),
    salary: number(from['salary'], EQUITY_DEFAULTS.salary, 0, SALARY_MAX),
    growthPct: number(from['growthPct'], EQUITY_DEFAULTS.growthPct, GROWTH_MIN, GROWTH_MAX),
    points: number(from['points'], EQUITY_DEFAULTS.points, 0, POINTS_MAX),
  };
}

/**
 * The employer's stocks and the salary (ES2, ADR 0107): the Planner's Equity tab sets them, the
 * chart and the watchlist mark the stocks. Kept in the browser until Phase DEF moves it to app.db.
 */
export const useEquityStore = create<EquityState>()(
  persist(
    (set) => ({
      ...EQUITY_DEFAULTS,
      setStock: (kind, symbol) => {
        set(kind === 'espp' ? { espp: symbol } : { rsu: symbol });
      },
      update: (changes) => {
        set(changes);
      },
    }),
    {
      name: 'chartlab.equity',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      merge: (persisted, current) => ({ ...current, ...readEquity(persisted) }),
    },
  ),
);

/** The badge of `symbol`: "ESPP", "RSU", "ESPP·RSU", or null when it is neither. */
export function equityLabel(symbol: string, { espp, rsu }: Pick<EquityData, 'espp' | 'rsu'>) {
  const kinds = [espp === symbol && 'ESPP', rsu === symbol && 'RSU'].filter(Boolean);
  return kinds.length === 0 ? null : kinds.join('·');
}

/** The year's taxable salary: the monthly one grown from `from` (this year) to `year`. */
export const yearSalary = (data: EquityData, year: number, from: number) =>
  data.salary * 12 * (1 + data.growthPct / 100) ** (year - from);
