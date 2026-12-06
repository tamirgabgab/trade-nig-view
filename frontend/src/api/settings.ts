import { apiGet, apiPut, isRecord, type Schemas } from './client.ts';

/** The app's settings document as the API sends it (DEF0, ADR 0119): always whole (the server
 *  fills a missing section with its defaults). */
export type AppSettings = Required<Schemas['AppSettings']>;
export type RiskDefaults = Schemas['RiskDefaults'];

export interface StoredSettings {
  /** 0 = never saved (every default). */
  revision: number;
  settings: AppSettings;
}

/** The shape only: each value is checked by the stores it goes to (their `sanitize`). */
function parse(body: unknown): StoredSettings {
  if (!isRecord(body) || typeof body['revision'] !== 'number' || !isRecord(body['settings'])) {
    throw new Error('Malformed settings response');
  }
  return { revision: body['revision'], settings: body['settings'] as AppSettings };
}

export function fetchSettings(): Promise<StoredSettings> {
  return apiGet('/settings', parse);
}

/** Save the whole document on top of `revision`; a stale one is a 409 (`ApiError`).
 *  `keepalive` survives the page closing. */
export function saveSettings(
  revision: number,
  settings: AppSettings,
  keepalive = false,
): Promise<StoredSettings> {
  return apiPut('/settings', { revision, settings }, parse, keepalive ? { keepalive } : {});
}
