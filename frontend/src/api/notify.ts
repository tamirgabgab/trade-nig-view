import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import { settled } from './settled.ts';

/**
 * Settings › Notifications' Telegram state and its test message (NT1, ADR 0162): whether the bot
 * is set up, on and sending, the last message and error, and the outbox's counts. Never a token
 * or a chat id.
 */
export type NotifyStatus = Schemas['NotifyStatus'];

function parseStatus(body: unknown): NotifyStatus {
  if (!isRecord(body) || typeof body['state'] !== 'string') {
    throw new Error('Unexpected notifications response');
  }
  return body as NotifyStatus;
}

export function useNotifyStatus() {
  return useQuery({
    queryKey: ['notify'],
    queryFn: ({ signal }) => apiGet('/notify', parseStatus, { signal }),
    refetchInterval: 30_000,
  });
}

/** Send a test message now (no quiet hours, no cap); the state is read again after. */
export function useSendTest() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => apiPost('/notify/test', {}, () => undefined),
    onSettled: settled(() => client.invalidateQueries({ queryKey: ['notify'] })),
  });
}
