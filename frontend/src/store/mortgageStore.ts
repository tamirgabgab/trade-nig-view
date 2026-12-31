import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import type { LedgerLoan } from '../api/ledger.ts';
import type { HoldingMortgageRequest, MortgageRequest, RefinanceRequest } from '../api/mortgage.ts';
import { localToday } from '../components/lessonsView.ts';
import { monthsLater } from './hindsightStore.ts';
import {
  newTerms,
  termsRequest,
  TRACK_RATE,
  TRACK_TYPES,
  type HomeForm,
  type TrackTerms,
  type TrackType,
} from './plannerHomeStore.ts';
import { sameKinds } from './plannerStore.ts';
import { useSettingsStore } from './settingsStore.ts';

/** The most tracks of a loan (`MAX_TRACKS`). */
export const MOST_TRACKS = 3;

/** The new loan offered for a track (MG4). */
export interface NewLoan {
  /** The track is refinanced; else it stays. */
  on: boolean;
  type: 'same' | TrackType;
  /** Of a variable rate of another kind; the same kind's is the track's. */
  resetYears: number;
  /** The rate is typed; else today's average of such loans. */
  ownRate: boolean;
  /** As a track's: prime's is its spread. */
  rate: number;
  /** The length is typed; else as long as the track has left. */
  ownMonths: boolean;
  months: number;
  /** The average rates the track's fee is by, as the repayment's. */
  ownAverage: boolean;
  average: number;
  ownGranted: boolean;
  granted: number;
}

export interface MortgageTrack extends TrackTerms {
  /** Shekels: see `amounts`. */
  amount: number;
  /** From the day the loan was taken. */
  months: number;
  to: NewLoan;
}

/** What the tab answers: repay a part of the loan, or replace it by a new one (MG4). */
export type MortgageMode = 'repay' | 'refinance';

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
  /** Of a refinancing: the fee is added to the new loan, not paid on the day. */
  feeInLoan: boolean;
  /** Every other cost of it, in shekels. */
  costs: number;
}

/** A track is refinanced as it is, at today's average rate, until another offer is typed. */
const newLoan = (type: TrackType): NewLoan => ({
  on: true,
  type: 'same',
  resetYears: 5,
  ownRate: false,
  rate: TRACK_RATE[type],
  ownMonths: false,
  months: 240,
  ownAverage: false,
  average: 4.5,
  ownGranted: false,
  granted: 4.5,
});

/** A track in the form: its terms, size and length, and an offer for it. */
export const mortgageTrack = (
  terms: TrackTerms,
  amount: number,
  months: number,
): MortgageTrack => ({ ...terms, amount, months, to: newLoan(terms.type) });

const track = (type: TrackType, amount: number, rate: number) =>
  mortgageTrack({ ...newTerms(type), rate }, amount, 288);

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
  feeInLoan: false,
  costs: 0,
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
    .map(({ share, years, ...terms }) =>
      mortgageTrack(terms, Math.round((borrowed * share) / shares), Math.round(years * 12)),
    )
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
      mortgageTrack(
        {
          ...newTerms(kind === 'prime' ? kind : linked ? `${kind}_linked` : kind),
          rate: loan.rate_pct,
          repayment: loan.repayment,
          resetYears: loan.reset_years,
        },
        Math.round(loan.now * 100) / 100,
        loan.months,
      ),
    ],
  });
}

/** Why the form cannot run; null: it can. */
export function lacks(form: MortgageForm, mode: MortgageMode = 'repay'): string | null {
  if (form.start === '') return 'Enter the day the loan was taken.';
  if (form.tracks.length === 0) return 'Add a track.';
  if (mode === 'refinance')
    return form.tracks.some((t) => t.to.on) ? null : 'Mark a track to refinance.';
  if (form.money === 'holding' && form.holding === null) return 'Pick the holding to sell from.';
  return null;
}

/** The loan and the years ahead, of both modes. */
const loanRequest = (form: MortgageForm) => ({
  start: form.start,
  amounts: form.amounts,
  tracks: form.tracks.map((t) => ({
    amount: t.amount,
    months: Math.round(t.months),
    ...termsRequest(t),
  })),
  day: form.day === '' ? null : form.day,
  notice: form.notice,
  inflation_pct: form.inflation,
  rate_pct: form.ownRate ? form.rate : null,
});

/** The new loan has equal payments, or an equal principal where the track has. */
export function toRefinance(form: MortgageForm): RefinanceRequest {
  return {
    ...loanRequest(form),
    new: form.tracks.map(({ to, ...track }) => {
      if (!to.on) return null;
      const same = to.type === 'same';
      const { kind, linked } = termsRequest({ ...track, type: newType(track, to) });
      const averaged = hasDiscounting(track);
      return {
        kind,
        linked,
        reset_years: Math.round(same ? track.resetYears : to.resetYears),
        repayment: track.repayment === 'equal_principal' ? 'equal_principal' : 'spitzer',
        months: to.ownMonths ? Math.round(to.months) : null,
        rate_pct: to.ownRate ? to.rate : null,
        average_pct: averaged && to.ownAverage ? to.average : null,
        granted_pct: averaged && to.ownGranted ? to.granted : null,
      };
    }),
    fee_in_loan: form.feeInLoan,
    costs: form.costs,
  };
}

/** The kind of the loan a track is replaced by. */
export const newType = (track: TrackTerms, to: NewLoan): TrackType =>
  to.type === 'same' ? track.type : to.type;

/** The fee of a rate fixed for more than a year has discounting, by average rates. */
export const hasDiscounting = (track: TrackTerms): boolean =>
  track.type !== 'prime' && (track.type.startsWith('fixed') || Math.round(track.resetYears) > 1);

export function toMortgage(form: MortgageForm): MortgageRequest | HoldingMortgageRequest {
  const body: MortgageRequest = {
    ...loanRequest(form),
    track: form.track,
    amount: form.whole ? null : form.amount,
    fee_way: form.feeWay,
    average_pct: form.ownAverage ? form.average : null,
    granted_pct: form.ownGranted ? form.granted : null,
    return_pct: form.yearly,
    tax_pct: form.tax ?? useSettingsStore.getState().planner.gains_tax_pct,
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
  const types = TRACK_TYPES.map(([type]) => type);
  const tracks = (Array.isArray(saved['tracks']) ? saved['tracks'] : [])
    .filter(isRecord)
    .map((t) => {
      const type = oneOf(types, sameKinds(row, t).type, 'fixed');
      // Without an offer (a form of before MG4) or a part of one: its own kind's.
      return { ...sameKinds({ ...row, to: newLoan(type) }, t), type };
    })
    .map((t) => ({
      ...t,
      to: { ...t.to, type: oneOf(['same', ...types], t.to.type, 'same') },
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

/** The Mortgage tab's last form and mode, in this browser. */
export const useMortgageStore = create<{
  form: MortgageForm;
  /** Beside the form: Reset inputs keeps it. */
  mode: MortgageMode;
  setMode: (mode: MortgageMode) => void;
  update: (changes: Partial<MortgageForm>) => void;
  reset: () => void;
}>()(
  persist(
    (set) => ({
      form: exampleMortgage(),
      mode: 'repay',
      setMode: (mode) => {
        set({ mode });
      },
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
      partialize: (s) => ({ form: s.form, mode: s.mode }),
      merge: (persisted, current) => {
        const saved = isRecord(persisted) ? persisted : {};
        return {
          ...current,
          form: readMortgage(saved['form']),
          mode: saved['mode'] === 'refinance' ? 'refinance' : 'repay',
        };
      },
    },
  ),
);

/** The form and the mode as they are now, and how to put them back. */
export const keepMortgage = () => {
  const { form, mode } = useMortgageStore.getState();
  return () => {
    useMortgageStore.setState({ form, mode });
  };
};
