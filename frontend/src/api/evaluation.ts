import { useQuery } from '@tanstack/react-query';

import type { EquityBand } from '../components/EquityChart.tsx';

import { apiGet, isRecord, type Schemas } from './client.ts';
import type { ProfileId } from './strategies.ts';

/**
 * Honest evaluation (AG5, ADR 0095): a live account's or a forward paper agent's record against
 * its models' records (`/api/agents/{id}/evaluation`), and the forecast's calibration under a
 * profile's board (`/api/recommendations/{profile}/calibration`). Nothing here writes.
 */

export type Evaluation = Schemas['EvaluationOut'];
export type Band = Schemas['BandOut'];
export type Calibration = Schemas['CalibrationOut'];
export type BoardCalibration = Schemas['BoardCalibration'];
export type SymbolForward = Schemas['SymbolForward'];

function need(body: unknown, key: string, what: string): object {
  if (!isRecord(body) || !(key in body)) throw new Error(`Unexpected ${what} response`);
  return body;
}

const STALE_MS = 5 * 60_000;
const COMPUTING_MS = 5_000; // a model's record walked again in the background

export const useEvaluation = (id: string, compare: string | null = null, enabled = true) =>
  useQuery({
    queryKey: ['evaluation', id, compare],
    queryFn: () => {
      const params = compare === null ? '' : `?compare=${encodeURIComponent(compare)}`;
      return apiGet(
        `/agents/${encodeURIComponent(id)}/evaluation${params}`,
        (b) => need(b, 'band', 'evaluation') as Evaluation,
      );
    },
    // A full run on the backend: again only while a record is computing, else when stale.
    refetchInterval: (q) => (q.state.data?.band.status === 'computing' ? COMPUTING_MS : false),
    staleTime: STALE_MS,
    enabled,
  });

/** The tab's label: below the band said in it (no notification: the service's toast is). */
export function useEvaluationLabel(id: string, enabled = true): string {
  const below = useEvaluation(id, null, enabled).data?.band.state === 'below';
  return below ? 'Track record (below the band)' : 'Track record';
}

export const useBoardCalibration = (profile: ProfileId, model: string | null) =>
  useQuery({
    queryKey: ['board-calibration', profile, model],
    queryFn: () => {
      const params = model === null ? '' : `?model=${encodeURIComponent(model)}`;
      return apiGet(
        `/recommendations/${encodeURIComponent(profile)}/calibration${params}`,
        (b) => need(b, 'forward', 'calibration') as BoardCalibration,
      );
    },
    staleTime: 10 * 60_000,
  });

/** "Not enough yet (12 of 60 returns)", or null when it is shown. */
export function notYet(
  e: { have: number; need: number; ok: boolean },
  what: string,
): string | null {
  return e.ok ? null : `Not enough yet (${String(e.have)} of ${String(e.need)} ${what})`;
}

/** The band to draw on the curve (AG5): only once its models' records are in. */
export function drawnBand(band: Band | undefined): EquityBand | null {
  if (band?.status !== 'ready') return null;
  const { p5 = [], p50 = [], p95 = [], lower = [] } = band;
  return { p5, p50, p95, lower };
}
