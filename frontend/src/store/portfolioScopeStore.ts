import { create } from 'zustand';

import type { LedgerCurrency } from '../api/ledger.ts';

/** What the Portfolio shows (WV6): the account, Performance's currency and Day by day's year. A
 *  day's page shows the same, and Back finds them as they were. For this session only. */
export interface PortfolioScope {
  /** Null: every real account. */
  account: number | null;
  currency: LedgerCurrency;
  /** Null: the newest. */
  year: number | null;
}

export const usePortfolioScope = create<PortfolioScope>()(() => ({
  account: null,
  currency: 'ILS',
  year: null,
}));
