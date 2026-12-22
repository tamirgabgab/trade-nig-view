import { create } from 'zustand';

import type { LedgerIssuer } from '../api/ledger.ts';

/**
 * What the user confirmed each symbol is to the tax (Portfolio › Income & tax), as the Planner page
 * last read it. A plan's request carries the ones of its own assets, so the Planner's endpoints
 * never read the ledger, and a plan Claude runs has only the app's suggestion.
 */
export const useIssuerStore = create<{ issuers: Readonly<Record<string, LedgerIssuer>> }>(() => ({
  issuers: {},
}));
