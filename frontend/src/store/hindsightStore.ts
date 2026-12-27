import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import type { HindsightRequest } from '../api/hindsight.ts';
import { parseDay } from '../components/dateText.ts';
import { fxField } from './fxChoice.ts';
import { issuerOf, sameKinds, type PlannerForm } from './plannerStore.ts';
import { useSettingsStore } from './settingsStore.ts';

/** The Planner's most stocks and deposits (`MixIn.assets`, `MAX_DEPOSITS`). */
export const MOST_STOCKS = 60;
export const MOST_DEPOSITS = 2000;
export const MOST_ROWS = 20;

export interface HindsightStock {
  symbol: string;
  currency: 'USD' | 'ILS';
  /** An assumed yearly yield and the tax withheld abroad, in %, as Market's (0 but when copied). */
  dividendYield: number;
  withheld: number;
}

export type Unit = 'days' | 'weeks' | 'months' | 'years';
/** How a repeated deposit's amount changes: never, by a raise, or one typed after another. */
export type Change = 'same' | 'raise' | 'list';

export interface HindsightEvery {
  start: string;
  amount: number;
  every: number;
  unit: Unit;
  /** 0: until the plan ends. */
  times: number;
  change: Change;
  raisePct: number;
  raiseSum: number;
  /** A raise a year, not one a deposit. */
  raiseYearly: boolean;
  indexed: boolean;
  /** "1000, 1500, 800", and whether the deposits end with it (else the last one repeats). */
  amounts: string;
  listEnds: boolean;
}

/** How often one may decide: with every deposit, every so many months, every `months` typed, or
 *  on the first day alone ('0'). */
export type Often = 'deposits' | '1' | '3' | '6' | '12' | '24' | 'n' | '0';
export interface Rhythm {
  often: Often;
  months: number;
}

export interface HindsightForm {
  stocks: HindsightStock[];
  deposits: { date: string; amount: number }[];
  every: HindsightEvery[];
  currency: 'ILS' | 'USD';
  /** '': the last day with prices. */
  end: string;
  buy: Rhythm;
  switch: Rhythm;
  /** The calendar month a decision falls in, 1 to 12; 0: counted from the first deposit. */
  month: number;
  limits: { least: number; most: number };
  cash: {
    kind: 'none' | 'rate' | 'boi';
    rate: number;
    spread: number;
    deposit: boolean;
    managed: boolean;
  };
  costs: {
    deposit: number;
    buy: number;
    sell: number;
    management: number;
    monthly: number;
    least: number;
    conversion: number;
    whole: boolean;
  };
  /** The rates typed here; null: Settings › Planner's. */
  taxes: { gains: number | null; dividend: number | null; base: PlannerForm['taxes']['base'] };
  useFx: boolean;
  inflation: { mode: 'historical' | 'assumed'; mean: number };
}

export const NEW_EVERY: HindsightEvery = {
  start: '',
  amount: 1000,
  every: 1,
  unit: 'months',
  times: 0,
  change: 'same',
  raisePct: 0,
  raiseSum: 0,
  raiseYearly: true,
  indexed: false,
  amounts: '',
  listEnds: false,
};

export const DEFAULT_HINDSIGHT: HindsightForm = {
  stocks: [],
  deposits: [{ date: '2015-01-02', amount: 10_000 }],
  every: [],
  currency: 'ILS',
  end: '',
  buy: { often: '12', months: 9 },
  switch: { often: '12', months: 9 },
  month: 1,
  limits: { least: 0, most: 0 },
  cash: { kind: 'none', rate: 2, spread: 0, deposit: false, managed: true },
  costs: {
    deposit: 0,
    buy: 0.08,
    sell: 0.06,
    management: 0,
    monthly: 0,
    least: 0,
    conversion: 0,
    whole: false,
  },
  taxes: { gains: null, dividend: null, base: 'nominal' },
  useFx: true,
  inflation: { mode: 'historical', mean: 2.5 },
};

/** Digits in groups of three with a comma between them: 1,000 or 1,250,000. */
const GROUPED = /^\d{1,3}(,\d{3})+(\.\d+)?$/;

/** The amounts of a typed list ("1000, 1500, 800"), or null when it does not read as one. A comma
 *  with no space after it is a thousands separator where it can be one; a list that is one such
 *  number may be either ("500,800"), so it is refused. */
export function readAmounts(text: string): number[] | null {
  const parts = text.split(/,(?=\s|$)|[\s;₪$]+/).filter((part) => part !== '');
  if (parts.length === 1 && GROUPED.test(parts[0] ?? '')) return null;
  const amounts = parts.flatMap((part) =>
    GROUPED.test(part) ? [Number(part.replaceAll(',', ''))] : part.split(',').map(readAmount),
  );
  return amounts.length > 0 && amounts.every((a) => a >= 0) ? amounts : null;
}

const readAmount = (text: string) => (/^\d+(\.\d+)?$/.test(text) ? Number(text) : Number.NaN);

/** Rows of a date and an amount, pasted from a spreadsheet or typed; or the first line that is not
 *  one (a third column is refused, never joined to the amount). */
export function readDeposits(text: string): { date: string; amount: number }[] | string {
  const out: { date: string; amount: number }[] = [];
  for (const [index, line] of text.split(/\r?\n/).entries()) {
    if (line.trim() === '') continue;
    const [, day = '', sum = ''] =
      /^\s*(\d{1,2} [a-z]+ \d{4}|[\d./-]+)[\s,;]+[₪$]?\s*(\d[\d,]*(?:\.\d+)?)\s*[₪$]?\s*$/i.exec(
        line,
      ) ?? [];
    const date = parseDay(day);
    const amount = readAmount(sum.replaceAll(',', ''));
    if (date === null || !(amount > 0)) {
      return `Line ${String(index + 1)} is not a date and an amount: ${line.trim()}`;
    }
    out.push({ date, amount });
  }
  return out;
}

/** What the form still needs before it can run; null: nothing. */
export function missing({ stocks, deposits, every }: HindsightForm): string | null {
  if (stocks.length === 0) return 'Add a stock to run.';
  const empty = every.findIndex((r) => r.change === 'list' && readAmounts(r.amounts) === null);
  if (empty >= 0) return `Type the amounts of repeated deposit ${String(empty + 1)}.`;
  return [...deposits.map((d) => d.date), ...every.map((r) => r.start)].some((d) => d !== '')
    ? null
    : 'Enter the day of a deposit.';
}

const rhythm = ({ often, months }: Rhythm, month: number) => ({
  every_months: often === 'deposits' ? 0 : often === 'n' ? months : Number(often),
  month: month === 0 ? null : month,
  deposits: often === 'deposits',
});

/** The API request of a form (rows without a date or an amount are left out). */
export function toHindsight(form: HindsightForm): HindsightRequest {
  const { cash, costs, taxes, inflation } = form;
  const settings = useSettingsStore.getState().planner;
  return {
    assets: form.stocks.map((s) => ({
      symbol: s.symbol,
      weight: 1,
      currency: s.currency,
      dividend_yield_pct: s.dividendYield,
      withheld_abroad_pct: s.withheld,
      ...issuerOf(s.symbol),
    })),
    use_fx: form.useFx,
    ...fxField('settings'),
    deposits: form.deposits
      .filter((d) => d.date !== '' && d.amount > 0)
      .map((d) => ({ date: d.date, amount: d.amount })),
    recurring: form.every
      .filter((r) => r.start !== '')
      .map((r) => {
        const amounts = r.change === 'list' ? (readAmounts(r.amounts) ?? []) : [];
        const raise = r.change === 'raise';
        return {
          start: r.start,
          amount: r.amount,
          every: r.every,
          unit: r.unit,
          count: r.change === 'list' && r.listEnds ? amounts.length : r.times,
          raise_pct: raise ? r.raisePct : 0,
          raise_sum: raise ? r.raiseSum : 0,
          raise_yearly: r.raiseYearly,
          indexed: raise && r.indexed,
          amounts,
        };
      }),
    deposit_currency: form.currency,
    end: form.end === '' ? null : form.end,
    buy: rhythm(form.buy, form.month),
    switch: rhythm(form.switch, form.month),
    least_months: form.limits.least,
    most_months: form.limits.most,
    cash: {
      source: cash.kind === 'boi' ? 'boi' : 'rate',
      rate_pct: cash.kind === 'rate' ? cash.rate : 0,
      spread_pct: cash.spread,
      deposit: cash.deposit,
      managed: cash.managed,
    },
    costs: {
      deposit_pct: costs.deposit,
      buy_pct: costs.buy,
      sell_pct: costs.sell,
      management_pct: costs.management,
      monthly_fee: costs.monthly,
      least_commission: costs.least,
      conversion_pct: costs.conversion,
    },
    whole_shares: costs.whole,
    // Settings' as they are now, so a change there marks the results (UI1).
    taxes: {
      gains_pct: taxes.gains ?? settings.gains_tax_pct,
      dividend_pct: taxes.dividend ?? settings.dividend_tax_pct,
      base: taxes.base,
      losses: settings.losses,
    },
    inflation: {
      mode: inflation.mode,
      mean_pct: inflation.mean,
      sd_pct: 0,
      persistence: 0,
    },
  };
}

/** What of the Market plan this form cannot hold, for the message after a copy. */
export const notCopied = ({ equity, rule }: PlannerForm): string[] => [
  ...(equity ? ['the Equity tab’s sales'] : []),
  ...(rule.kind === 'as_typed' ? [] : ['the deposit rule']),
];

/** What the Market plan has, in this form: its stocks, deposits, dates, costs and tax. A commission
 *  Market leaves at zero keeps the one here. */
export function fromMarket(market: PlannerForm, form: HindsightForm): Partial<HindsightForm> {
  const { fees, taxes } = market;
  const symbols = new Set<string>();
  return {
    stocks: market.assets.flatMap((a) => {
      const symbol = a.symbol.trim().toUpperCase();
      if (symbol === '' || symbols.has(symbol)) return [];
      symbols.add(symbol);
      const { currency, dividendYield, withheld = 0 } = a;
      return [{ symbol, currency, dividendYield, withheld }];
    }),
    deposits: market.deposits.map(({ date, amount }) => ({ date, amount })),
    every: market.recurring.map((r) => ({
      ...NEW_EVERY,
      start: r.start,
      amount: r.amount,
      every: r.everyMonths,
      times: r.count,
      change: r.indexed ? 'raise' : 'same',
      indexed: r.indexed,
    })),
    currency: 'ILS',
    end: market.end,
    costs: {
      ...form.costs,
      deposit: fees.deposit,
      buy: fees.buy === 0 ? form.costs.buy : fees.buy,
      sell: fees.sell === 0 ? form.costs.sell : fees.sell,
      management: fees.management,
      monthly: fees.monthly,
    },
    taxes: { gains: taxes.gains, dividend: taxes.dividend, base: taxes.base },
    useFx: market.useFx,
  };
}

const oneOf = <T extends string>(all: readonly T[], value: string, fallback: T): T =>
  all.find((x) => x === value) ?? fallback;
const OFTEN: readonly Often[] = ['deposits', '1', '3', '6', '12', '24', 'n', '0'];
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const day = (value: string) => (DATE.test(value) ? value : '');

/** A stored list's rows, each field of its kind (a list is not read by `sameKinds`). */
const rowsOf = <T extends object>(defaults: T, saved: unknown): T[] =>
  Array.isArray(saved) ? saved.filter(isRecord).map((row) => sameKinds(defaults, row)) : [];

/** The form as it was stored, what cannot be shown or sent put back to its default. */
export function readHindsight(saved: unknown): HindsightForm {
  if (!isRecord(saved)) return DEFAULT_HINDSIGHT;
  const D = DEFAULT_HINDSIGHT;
  const read = sameKinds(D, saved);
  const taxes = isRecord(saved['taxes']) ? saved['taxes'] : {};
  const rate = (value: unknown) => (typeof value === 'number' ? value : null);
  const often = (r: Rhythm): Rhythm => ({ ...r, often: oneOf(OFTEN, r.often, '12') });
  return {
    ...read,
    stocks: rowsOf(
      { symbol: '', currency: 'USD' as const, dividendYield: 0, withheld: 0 },
      saved['stocks'],
    )
      .filter((s) => s.symbol !== '')
      .map((s) => ({ ...s, currency: oneOf(['USD', 'ILS'], s.currency, 'USD') }))
      .slice(0, MOST_STOCKS),
    deposits: rowsOf({ date: '', amount: 1 }, saved['deposits'])
      .map((d) => ({ ...d, date: day(d.date) }))
      .slice(0, MOST_DEPOSITS),
    every: rowsOf(NEW_EVERY, saved['every'])
      .map((r) => ({
        ...r,
        start: day(r.start),
        unit: oneOf(['days', 'weeks', 'months', 'years'], r.unit, 'months'),
        change: oneOf(['same', 'raise', 'list'], r.change, 'same'),
      }))
      .slice(0, MOST_ROWS),
    currency: oneOf(['ILS', 'USD'], read.currency, 'ILS'),
    end: day(read.end),
    buy: often(read.buy),
    switch: often(read.switch),
    month: read.month >= 0 && read.month <= 12 ? read.month : 1,
    cash: { ...read.cash, kind: oneOf(['none', 'rate', 'boi'], read.cash.kind, 'none') },
    taxes: {
      gains: rate(taxes['gains']),
      dividend: rate(taxes['dividend']),
      base: oneOf(['nominal', 'real', 'currency', 'law'], read.taxes.base, 'nominal'),
    },
    inflation: {
      ...read.inflation,
      mode: oneOf(['historical', 'assumed'], read.inflation.mode, 'historical'),
    },
  };
}

/** A name's colour: one of the twelve series colours by its number, or the user's own. */
export type Colours = Readonly<Record<string, string>>;
const SLOTS = Array.from({ length: 12 }, (_, i) => String(i + 1));
const isOwn = (colour: string | undefined) => colour?.startsWith('#') === true;

/** The colours with those of `names` (the most held first) all different: a name keeps the one it
 *  had, a new one takes one no other name has, if there is, and past twelve names have none. */
export function withColours(saved: Colours, names: readonly string[]): Colours {
  const out = new Map(Object.entries(saved));
  const taken = new Set<string>();
  const asking = names.filter((name) => !isOwn(saved[name]));
  for (const [rank, name] of asking.entries()) {
    const slot = out.get(name);
    if (rank < SLOTS.length && slot !== undefined && !taken.has(slot)) taken.add(slot);
    else out.delete(name);
  }
  for (const name of asking.slice(0, SLOTS.length)) {
    if (out.has(name)) continue;
    const others = new Set(out.values());
    const slot = SLOTS.find((s) => !others.has(s)) ?? SLOTS.find((s) => !taken.has(s)) ?? '1';
    out.set(name, slot);
    taken.add(slot);
  }
  return Object.fromEntries(out);
}

const readColours = (saved: unknown): Colours =>
  isRecord(saved)
    ? Object.fromEntries(
        Object.entries(saved).filter(
          (entry): entry is [string, string] =>
            typeof entry[1] === 'string' &&
            (SLOTS.includes(entry[1]) || /^#[0-9a-f]{6}$/i.test(entry[1])),
        ),
      )
    : {};

/** The Hindsight tab's last form and its names' colours, in this browser (MX3a, MX3b). */
export const useHindsightStore = create<{
  form: HindsightForm;
  colours: Colours;
  update: (changes: Partial<HindsightForm>) => void;
  reset: () => void;
  /** Give each of a run's names a colour. */
  paint: (names: readonly string[]) => void;
  /** The user's own colour for a name. */
  colour: (name: string, own: string) => void;
  /** Drop the user's own colours. */
  unpaint: (names: readonly string[]) => void;
}>()(
  persist(
    (set) => ({
      form: DEFAULT_HINDSIGHT,
      colours: {},
      update: (changes) => {
        set((s) => ({ form: { ...s.form, ...changes } }));
      },
      reset: () => {
        set({ form: DEFAULT_HINDSIGHT });
      },
      paint: (names) => {
        set((s) => ({ colours: withColours(s.colours, names) }));
      },
      colour: (name, own) => {
        set((s) => ({ colours: { ...s.colours, [name]: own } }));
      },
      unpaint: (names) => {
        set((s) => ({
          colours: withColours(
            Object.fromEntries(Object.entries(s.colours).filter(([, c]) => !isOwn(c))),
            names,
          ),
        }));
      },
    }),
    {
      name: 'chartlab.hindsight',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ form: s.form, colours: s.colours }),
      merge: (persisted, current) => ({
        ...current,
        form: readHindsight(isRecord(persisted) ? persisted['form'] : undefined),
        colours: readColours(isRecord(persisted) ? persisted['colours'] : undefined),
      }),
    },
  ),
);
