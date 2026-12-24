import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { useSettingsStore } from '../store/settingsStore.ts';
import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import type { DecisionIn } from './journal.ts';
import { settled } from './settled.ts';

/**
 * The follow-ups (NT4, ADR 0167): each firing's paper shadow trade, newest first, and each
 * alert's record on its closed trades. Read like the alerts, every Screen refresh.
 */
export type ShadowTrade = Schemas['ShadowTrade'];
export type FollowUpRecord = Schemas['FollowUpRecord'];
export type FollowUps = Schemas['FollowUps'];

const KEY = ['follow-ups'];

function parse(body: unknown): FollowUps {
  if (isRecord(body) && Array.isArray(body['trades']) && Array.isArray(body['records']))
    return body as unknown as FollowUps; // the server's model, served as typed
  throw new Error('Unexpected /api/follow-ups response');
}

export function useFollowUps(enabled = true) {
  const every = useSettingsStore((s) => s.alerts.screen_refresh_s) * 1000;
  return useQuery({
    queryKey: KEY,
    queryFn: ({ signal }) => apiGet('/follow-ups', parse, { signal }),
    refetchInterval: every,
    enabled,
  });
}

/** "I took it": a DT13 decision recorded and linked to the trade; the journal reloads too. */
export function useTookIt() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: DecisionIn }) =>
      apiPost(`/follow-ups/${encodeURIComponent(id)}/decision`, decision, (b) => b as ShadowTrade),
    onSettled: settled(async () => {
      await client.invalidateQueries({ queryKey: KEY });
      await client.invalidateQueries({ queryKey: ['journal'] });
    }),
  });
}
