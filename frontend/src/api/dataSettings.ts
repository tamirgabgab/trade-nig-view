import { useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';

/**
 * Settings › Market data and Storage's facts and actions (DEF5, ADR 0128): `/settings/status`
 * (each provider's key set or not, never the key; a pending restart; `.env`'s values; the
 * files' sizes; the dollar now) and Clear the bars cache with its Undo.
 */

export type SettingsStatus = Schemas['StatusOut'];
export type Cleared = Schemas['ClearOut'];

export const STATUS_KEY = ['settings-status'];

function parse(body: unknown): SettingsStatus {
  if (!isRecord(body) || !Array.isArray(body['providers'])) {
    throw new Error('Unexpected settings status response');
  }
  return body as SettingsStatus;
}

function parseCleared(body: unknown): Cleared {
  if (!isRecord(body) || typeof body['bars'] !== 'number') {
    throw new Error('Unexpected clear response');
  }
  return body as Cleared;
}

export const useSettingsStatus = () =>
  useQuery({
    queryKey: STATUS_KEY,
    queryFn: ({ signal }) => apiGet('/settings/status', parse, { signal }),
  });

/** Clear the bars cache, or put the last clear back; the status (sizes, Undo) is read again. */
export function useBarsCache(): { clear: () => Promise<Cleared>; undo: () => Promise<Cleared> } {
  const client = useQueryClient();
  const run = (path: string) =>
    apiPost(path, {}, parseCleared).then((done) => {
      void client.invalidateQueries({ queryKey: STATUS_KEY });
      return done;
    });
  return { clear: () => run('/bars-cache/clear'), undo: () => run('/bars-cache/undo') };
}
