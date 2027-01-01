/** Where a number comes from (WV8, ADR 0273): a fact is a number and the parts that make it, down
 *  to its sources. The portfolio's are the backend's; a quote's and a table's total are the page's. */
import { useQuery } from '@tanstack/react-query';

import { apiGet, isRecord } from './client.ts';
import { LEDGER_KEY } from './ledger.ts';
import type { components, paths } from './schema.ts';

type Wire = components['schemas']['Fact'];
export type ExplainNumber = paths['/api/ledger/explain']['get']['parameters']['query']['number'];

/** A number of the real portfolio: the page's, an account's, or a holding's; a tax year's. */
export interface Address {
  number: ExplainNumber;
  year?: number;
  account_id?: number | null;
  symbol?: string;
}

/** A fact as the wire has it (what is its default is not sent), and what only the page knows. */
export type Fact = Pick<Wire, 'label' | 'value' | 'kind'> &
  Partial<Omit<Wire, 'label' | 'value' | 'kind' | 'currency' | 'parts'>> & {
    currency?: string | null;
    parts?: Fact[];
    /** Written with its "+" (a gain, a change). */
    signed?: boolean;
    /** A price's tick. */
    decimals?: number;
    /** A part the backend takes apart: asked when it is stepped into. */
    ask?: Address;
  };

const SIGNED = new Set<ExplainNumber>(['day', 'day_pct', 'profit', 'twr_pct', 'gain', 'gain_pct']);

/** The portfolio's number at `address`, taken apart now (null asks nothing). */
export const useExplanation = (address: Address | null) =>
  useQuery({
    queryKey: [...LEDGER_KEY, 'explain', address],
    queryFn: ({ signal }) => {
      const query = Object.entries(address ?? {}).flatMap(([k, v]) =>
        v == null ? [] : [[k, String(v)]],
      );
      return apiGet(
        `/ledger/explain?${new URLSearchParams(query).toString()}`,
        (body): Fact => {
          if (!isRecord(body) || typeof body['value'] !== 'number') {
            throw new Error('Unexpected /api/ledger/explain response');
          }
          return { ...(body as Wire), signed: address !== null && SIGNED.has(address.number) };
        },
        { signal },
      );
    },
    enabled: address !== null,
    gcTime: 0,
    retry: false,
  });
