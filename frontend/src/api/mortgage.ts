import { savedNow } from '../store/settingsSync.ts';
import { apiPost, checked, type Schemas } from './client.ts';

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
