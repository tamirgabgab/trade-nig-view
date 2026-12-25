import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';

import { PROVIDERS, type MarketData, type ProviderId } from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';

/**
 * Settings › Market data and Storage's facts and actions (DEF5, ADR 0129): `/settings/status`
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

/** The dollar rate's source, as Settings and Ctrl+K's calculator name it. */
export const RATE_SOURCES = { boi: 'Bank of Israel', yahoo: 'Yahoo' } as const;

/** Read with the screen's dollar source, so the rate's line follows it before it is saved. */
export function useSettingsStatus(enabled = true) {
  const fx = useSettingsStore((s) => s.marketData.fx_source);
  return useQuery({
    queryKey: [...STATUS_KEY, fx],
    queryFn: ({ signal }) => apiGet(`/settings/status?fx_source=${fx}`, parse, { signal }),
    enabled,
    placeholderData: keepPreviousData,
  });
}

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

export const known = (ids: readonly string[]): ProviderId[] =>
  ids.flatMap((id) => PROVIDERS.filter((p) => p === id));

/** The order that runs after the next start: Settings' own, or `.env`'s. */
export const chainOf = (md: MarketData, status: SettingsStatus): ProviderId[] =>
  md.providers ?? known(status.defaults.providers);

/** Whether what Settings says waits for a restart (the providers and Offline only). */
export const waitsForRestart = (md: MarketData, status: SettingsStatus): boolean =>
  chainOf(md, status).join() !== status.started_providers.join() ||
  (md.offline || status.offline_forced) !== status.offline;
