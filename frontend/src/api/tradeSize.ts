import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiDelete, apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import { settled } from './settled.ts';

/**
 * Sizing and the pre-trade check (DT4, DT5, ADR 0126): a Trade plan drawing's size at a fresh
 * price under every limit, and its PASS or BLOCK; a list's budget split, checked in order; and
 * today's entries, which the check counts. Paper only: a chosen paper account is read, never
 * written, and nothing is sent anywhere.
 */
export type SizeRequest = Schemas['SizeRequest'];
export type SizeResponse = Schemas['SizeResponse'];
export type ListRequest = Schemas['ListRequest'];
export type ListResponse = Schemas['ListResponse'];
export type Verdict = Schemas['VerdictOut'];
export type DayEntry = Schemas['DayEntry'];
export type DayEntryIn = Schemas['DayEntryIn'];

function need(body: unknown, key: string, what: string): object {
  if (!isRecord(body) || !(key in body)) throw new Error(`Unexpected ${what} response`);
  return body;
}

export const postSize = (request: SizeRequest) =>
  apiPost('/trade-plan/size', request, (b) => need(b, 'check', 'size') as SizeResponse);

export const postCheckList = (request: ListRequest) =>
  apiPost('/trade-plan/check-list', request, (b) => need(b, 'rows', 'check list') as ListResponse);

const ENTRIES_KEY = ['day-entries'];

export const useDayEntries = () =>
  useQuery({
    queryKey: ENTRIES_KEY,
    queryFn: () =>
      apiGet('/day-entries', (b) => {
        if (!Array.isArray(b)) throw new Error('Unexpected day entries response');
        return b as DayEntry[];
      }),
  });

/** Add and remove today's entries; each refreshes the list (and so the check that counts it). */
export function useDayEntryActions() {
  const client = useQueryClient();
  const settle = settled(() => client.invalidateQueries({ queryKey: ENTRIES_KEY }));
  const add = useMutation({
    mutationFn: (entry: DayEntryIn) =>
      apiPost('/day-entries', entry, (b) => need(b, 'id', 'day entry') as DayEntry),
    onSettled: settle,
  });
  const remove = useMutation({
    mutationFn: (id: string) => apiDelete(`/day-entries/${encodeURIComponent(id)}`),
    onSettled: settle,
  });
  return { add, remove };
}
