import { useQuery } from '@tanstack/react-query';

import { apiPost, isRecord, type Schemas } from './client.ts';

/**
 * The ORB scan (DT6, ADR 0127), `POST /api/scan/orb`: each symbol's opening-range state today
 * (not open yet, forming, waiting with its distance, triggered with the bar and price, expired),
 * most traded first. Refreshed at each 5m bar's close while its entry window is open.
 */

export type ScanResult = Schemas['ScanResponse'];
export type ScanRow = Schemas['ScanRow'];
export type ScanBody = Schemas['ScanRequest'];

export function parseScan(body: unknown): ScanResult {
  if (!isRecord(body) || !Array.isArray(body['rows']) || !Array.isArray(body['left_out'])) {
    throw new Error('Unexpected /api/scan/orb response');
  }
  return body as ScanResult;
}

const STEP_S = 300;
const SETTLE_MS = 5_000; // the provider's bar of the minute lands a few seconds after it

/**
 * Milliseconds to the next 5m bar's close (and a few seconds), or false once the window ended
 * and no row still waits for the window's last bar (late from the provider, DT17).
 */
export function nextScanMs(data: ScanResult | undefined, nowMs: number): number | false {
  if (data === undefined) return false;
  if (data.as_of >= data.window_end && !data.rows.some((r) => r.state === 'waiting')) return false;
  const now = nowMs / 1000;
  return Math.max((STEP_S - (now % STEP_S)) * 1000 + SETTLE_MS, 1_000);
}

export function useOrbScan(body: ScanBody, enabled: boolean) {
  return useQuery({
    queryKey: ['scan', 'orb', body],
    queryFn: ({ signal }) => apiPost('/scan/orb', body, parseScan, { signal }),
    enabled,
    refetchInterval: (query) => nextScanMs(query.state.data, Date.now()),
  });
}
