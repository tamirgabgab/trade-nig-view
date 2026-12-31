import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import type { LedgerLoan } from '../api/ledger.ts';
import type { HoldingMortgageRequest, MortgageRequest } from '../api/mortgage.ts';
import { localToday } from '../components/lessonsView.ts';
import { monthsLater } from './hindsightStore.ts';
import {
  newTerms,
  termsRequest,
  TRACK_TYPES,
  type HomeForm,
  type TrackTerms,
} from './plannerHomeStore.ts';
import { sameKinds } from './plannerStore.ts';
import { useSettingsStore } from './settingsStore.ts';

/** The most tracks of a loan (`MAX_TRACKS`). */
export const MOST_TRACKS = 3;

export interface MortgageTrack extends TrackTerms {
  /** Shekels: see `amounts`. */
  amount: number;
  /** From the day the loan was taken. */
  months: number;
}

/** The Mortgage tab's form (MG2). */
export interface MortgageForm {
  start: string;
  /** What a track's amount is: what is left of it today, or what was borrowed. */
  amounts: 'left' | 'borrowed';
  tracks: MortgageTrack[];
  /** The one repaid, from 0. */
  track: number;
  /** All that is left of it, whatever `amount` says. */
  whole: boolean;
  amount: number;
  /** '': today. */
  day: string;
  feeWay: 'dearer' | 'share' | 'last';
  notice: boolean;
  /** The average rate of new mortgages on the day is typed, not the Bank of Israel's. */
  ownAverage: boolean;
  average: number;
  /** The one of the day of the grant is typed. */
  ownGranted: boolean;
  granted: number;
  /** The money: new, or a holding's. */
  money: 'new' | 'holding';
  holding: { account: number; symbol: string } | null;
  /** The holding's price is typed, not its last close. */
  ownPrice: boolean;
  price: number;
  yearly: number;
  inflation: number;
  /** null: Settings › Tax's. */
  tax: number | null;
  /** The Bank of Israel's rate after the repayment is typed; else it stays as it is. */
  ownRate: boolean;
  rate: number;
}

const track = (type: TrackTerms['type'], amount: number, rate: number): MortgageTrack => ({
  ...newTerms(type),
  amount,
  months: 288,
  rate,
});

/** An example: ₪1,000,000 left for 20 years, a third fixed, a third prime and a third linked to the
 *  CPI with a rate set again every five years; taken four years ago. */
export const exampleMortgage = (): MortgageForm => ({
  start: monthsLater(localToday(), -48),
  amounts: 'left',
  tracks: [
    track('fixed', 333_000, 4.8),
    track('prime', 333_000, -0.5),
    track('variable_linked', 334_000, 3.2),
  ],
  track: 0,
  whole: false,
  amount: 100_000,
  day: '',
  feeWay: 'dearer',
  notice: true,
  ownAverage: false,
  average: 4.5,
  ownGranted: false,
  granted: 4.5,
  money: 'new',
  holding: null,
  ownPrice: false,
  price: 100,
  yearly: 6,
  inflation: 2,
  tax: null,
  ownRate: false,
  rate: 4,
});

/** Another loan in the form: all of its first track is repaid, today, by its own average rates. */
const loanOf = (loan: Pick<MortgageForm, 'start' | 'amounts' | 'tracks'>) => ({
  ...loan,
  track: 0,
  whole: true,
  day: '',
  ownAverage: false,
  ownGranted: false,
});

/** The Apartment tab's mortgage, as it was borrowed, without the tracks that have ended; null: it has
 *  none left. */
export function fromApartment(home: HomeForm): Partial<MortgageForm> | null {
  const borrowed = home.price - home.equity;
  const shares = home.tracks.reduce((sum, t) => sum + t.share, 0);
  if (borrowed <= 0 || shares <= 0 || home.start === '') return null;
  const tracks = home.tracks
    .map(({ share, years, ...terms }) => ({
      ...terms,
      amount: Math.round((borrowed * share) / shares),
      months: Math.round(years * 12),
    }))
    .filter((t) => monthsLater(home.start, t.months) > localToday());
  return tracks.length === 0 ? null : loanOf({ start: home.start, amounts: 'borrowed', tracks });
}

/** A loan of Net worth, by what is left of it today; null: it is over, not computed, or prime and
 *  linked, which is not a mortgage's track. */
export function fromLoan(loan: LedgerLoan): Partial<MortgageForm> | null {
  const { linked, rate_kind: kind } = loan;
  if (loan.now === null || loan.now <= 0 || (kind === 'prime' && linked)) return null;
  return loanOf({
    start: loan.day,
    amounts: 'left',
    tracks: [
      {
        ...newTerms(kind === 'prime' ? kind : linked ? `${kind}_linked` : kind),
        rate: loan.rate_pct,
        repayment: loan.repayment,
        resetYears: loan.reset_years,
        amount: Math.round(loan.now * 100) / 100,
        months: loan.months,
      },
    ],
  });
}

/** Why the form cannot run; null: it can. */
export function lacks(form: MortgageForm): string | null {
  if (form.start === '') return 'Enter the day the loan was taken.';
  if (form.tracks.length === 0) return 'Add a track.';
  if (form.money === 'holding' && form.holding === null) return 'Pick the holding to sell from.';
  return null;
}

export function toMortgage(form: MortgageForm): MortgageRequest | HoldingMortgageRequest {
  const body: MortgageRequest = {
    start: form.start,
    amounts: form.amounts,
    tracks: form.tracks.map((t) => ({
      amount: t.amount,
      months: Math.round(t.months),
      ...termsRequest(t),
    })),
    track: form.track,
    amount: form.whole ? null : form.amount,
    day: form.day === '' ? null : form.day,
    fee_way: form.feeWay,
    notice: form.notice,
    average_pct: form.ownAverage ? form.average : null,
    granted_pct: form.ownGranted ? form.granted : null,
    return_pct: form.yearly,
    inflation_pct: form.inflation,
    tax_pct: form.tax ?? useSettingsStore.getState().planner.gains_tax_pct,
    rate_pct: form.ownRate ? form.rate : null,
    draw: false,
  };
  if (form.money === 'new' || form.holding === null) return body;
  const { account, symbol } = form.holding;
  return { ...body, account_id: account, symbol, price: form.ownPrice ? form.price : null };
}

const oneOf = <T extends string>(all: readonly T[], value: string, fallback: T): T =>
  all.find((x) => x === value) ?? fallback;

/** The form as it was stored, what cannot be shown or sent put back to the example's. */
export function readMortgage(saved: unknown): MortgageForm {
  const D = exampleMortgage();
  if (!isRecord(saved)) return D;
  const read = sameKinds(D, saved);
  const row = track('fixed', 100_000, 4.8);
  const tracks = (Array.isArray(saved['tracks']) ? saved['tracks'] : [])
    .filter(isRecord)
    .map((t) => sameKinds(row, t))
    .map((t) => ({
      ...t,
      type: oneOf(
        TRACK_TYPES.map(([type]) => type),
        t.type,
        'fixed',
      ),
      repayment: oneOf(['spitzer', 'equal_principal', 'grace', 'balloon'], t.repayment, 'spitzer'),
    }))
    .slice(0, MOST_TRACKS);
  const of = saved['holding'];
  const known =
    isRecord(of) && typeof of['account'] === 'number' && typeof of['symbol'] === 'string';
  return {
    ...read,
    start: /^\d{4}-\d{2}-\d{2}$/.test(read.start) ? read.start : D.start,
    day: /^\d{4}-\d{2}-\d{2}$/.test(read.day) ? read.day : '',
    tracks: tracks.length === 0 ? D.tracks : tracks,
    track:
      Number.isInteger(read.track) && read.track >= 0 && read.track < tracks.length
        ? read.track
        : 0,
    amounts: oneOf(['left', 'borrowed'], read.amounts, 'left'),
    feeWay: oneOf(['dearer', 'share', 'last'], read.feeWay, 'dearer'),
    money: oneOf(['new', 'holding'], read.money, 'new'),
    holding: known ? { account: of['account'] as number, symbol: of['symbol'] as string } : null,
    tax: typeof saved['tax'] === 'number' ? saved['tax'] : null,
  };
}

/** The Mortgage tab's last form, in this browser. */
export const useMortgageStore = create<{
  form: MortgageForm;
  update: (changes: Partial<MortgageForm>) => void;
  reset: () => void;
}>()(
  persist(
    (set) => ({
      form: exampleMortgage(),
      update: (changes) => {
        set((s) => ({ form: { ...s.form, ...changes } }));
      },
      reset: () => {
        set({ form: exampleMortgage() });
      },
    }),
    {
      name: 'chartlab.mortgage',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ form: s.form }),
      merge: (persisted, current) => ({
        ...current,
        form: readMortgage(isRecord(persisted) ? persisted['form'] : undefined),
      }),
    },
  ),
);

/** The form as it is now, and how to put it back. */
export const keepMortgage = () => {
  const { form, update } = useMortgageStore.getState();
  return () => {
    update(form);
  };
};
