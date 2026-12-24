import { useQuery } from '@tanstack/react-query';

import { apiGet, isRecord, type Schemas } from './client.ts';

/**
 * Settings › Keys & privacy and About (DEF11, ADR 0141): each key set or not (never a key), what
 * leaves the machine, and the diagnostics About copies.
 */

export type Privacy = Schemas['PrivacyOut'];
export type Diagnostics = Schemas['DiagnosticsOut'];

function parsePrivacy(body: unknown): Privacy {
  if (!isRecord(body) || !Array.isArray(body['keys']) || !Array.isArray(body['destinations'])) {
    throw new Error('Unexpected privacy response');
  }
  return body as Privacy;
}

function parseDiagnostics(body: unknown): Diagnostics {
  if (!isRecord(body) || typeof body['app'] !== 'string' || !isRecord(body['changed'])) {
    throw new Error('Unexpected diagnostics response');
  }
  return body as Diagnostics;
}

export function usePrivacy() {
  return useQuery({
    queryKey: ['settings-privacy'],
    queryFn: ({ signal }) => apiGet('/settings/privacy', parsePrivacy, { signal }),
  });
}

export function useDiagnostics() {
  return useQuery({
    queryKey: ['diagnostics'],
    queryFn: ({ signal }) => apiGet('/diagnostics', parseDiagnostics, { signal }),
    retry: false, // Copy diagnostics waits for it
  });
}
