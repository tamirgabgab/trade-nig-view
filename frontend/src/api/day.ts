import { useQuery } from '@tanstack/react-query';

import { apiGet, checked, type Schemas } from './client.ts';
import { LEDGER_KEY, type LedgerCurrency } from './ledger.ts';
import { POLL_MS } from './today.ts';

/** A page for a day (WV6, ADR 0270): `/api/day`, and the portfolio's part of it. */
export type Day = Schemas['DayResponse'];
export type LedgerDay = Schemas['LedgerDay'];

/** `live`: the day is today's, still changing. Every visit reads it again: a note, a decision or a
 *  transaction added elsewhere is of some day. */
const often = (live: boolean) => ({
  staleTime: 0,
  refetchInterval: live ? POLL_MS : (false as const),
});

export const useDay = (day: string, live: boolean) =>
  useQuery({
    ...often(live),
    queryKey: ['day', day],
    queryFn: ({ signal }) =>
      apiGet(`/day?day=${day}`, (b) => checked(b, 'markets', 'day') as Day, { signal }),
  });

export const useLedgerDay = (
  day: string,
  account: number | null,
  currency: LedgerCurrency,
  live: boolean,
) =>
  useQuery({
    ...often(live),
    queryKey: [...LEDGER_KEY, 'day', day, account, currency],
    queryFn: ({ signal }) => {
      const query = new URLSearchParams({ day, currency });
      if (account !== null) query.set('account_id', String(account));
      return apiGet(
        `/ledger/day?${query.toString()}`,
        (b) => checked(b, 'causes', 'portfolio day') as LedgerDay,
        { signal },
      );
    },
  });
