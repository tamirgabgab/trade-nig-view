import { savedNow } from '../store/settingsSync.ts';
import { apiPost, checked, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';

/** POST /api/planner/mortgage: a part of a mortgage repaid, or its money invested (MG2). */
export type MortgageRequest = Schemas['MortgageRequest'];
/** The same with the money of a holding: POST /api/ledger/repay-mortgage. */
export type HoldingMortgageRequest = Schemas['HoldingMortgageRequest'];
export type MortgageOption = Schemas['MortgageOptionOut'];
export type MortgageSale = Schemas['HoldingSaleOut'];
/** What both answer; the holding's with what is sold of it. */
export type MortgageResult = Schemas['MortgageOut'] &
  Partial<Omit<Schemas['HoldingMortgageOut'], keyof Schemas['MortgageOut']>>;

const read = (body: unknown) => checked(body, 'options', 'mortgage') as unknown as MortgageResult;

export async function runMortgage(
  request: MortgageRequest | HoldingMortgageRequest,
): Promise<MortgageResult> {
  if (!('account_id' in request)) return apiPost('/planner/mortgage', request, read);
  await savedNow(); // the sale's tax reads Settings › Tax
  return apiPost('/ledger/repay-mortgage', request, read);
}

/** The repayment from every start there is history for (MG3): POST /api/planner/mortgage/history. */
export type MortgageSweepRequest = Schemas['MortgageSweepRequest'];
export type MortgageMix = Schemas['MarketOptionIn'];
export type MortgageSweep = Schemas['MortgageSweepOut'];
/** The sweeps by length; with today's portfolio, also what it holds. */
export type MortgageHistory = Schemas['MortgageHistoryOut'] &
  Partial<Omit<Schemas['PortfolioMortgageHistory'], keyof Schemas['MortgageHistoryOut']>>;

const readHistory = (body: unknown) =>
  checked(body, 'sweeps', 'mortgage history') as unknown as MortgageHistory;

/** The money goes into a mix, or (null) into today's portfolio. */
export const sweepMortgage = (
  request: MortgageSweepRequest,
  market: MortgageMix | null,
  watch?: JobWatch,
) => {
  const at = market === null ? '/ledger/mortgage-history' : '/planner/mortgage/history';
  return runJob(
    `${at}/job`,
    market === null ? request : { ...request, market },
    `${at}/jobs`,
    readHistory,
    watch,
  );
};

/** Tracks of a mortgage replaced by new loans (MG4): POST /api/planner/mortgage/refinance. */
export type RefinanceRequest = Schemas['RefinanceRequest'];
export type RefinanceResult = Schemas['RefinanceOut'];
export type RefinancedTrack = Schemas['RefinancedTrackOut'];

export const refinanceMortgage = (request: RefinanceRequest): Promise<RefinanceResult> =>
  apiPost(
    '/planner/mortgage/refinance',
    request,
    (body) => checked(body, 'tracks', 'refinancing') as unknown as RefinanceResult,
  );

/** One track of it, taken in every month in history (since 2013, linked: 2011) and refinanced later. */
export type RefinanceHistory = Schemas['RefinanceHistoryOut'];

export const refinanceHistory = (
  request: Schemas['RefinanceHistoryRequest'],
): Promise<RefinanceHistory> =>
  apiPost(
    '/planner/mortgage/refinance/history',
    request,
    (body) => checked(body, 'sweeps', 'refinancing history') as unknown as RefinanceHistory,
  );
