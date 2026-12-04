import { useQuery } from '@tanstack/react-query';

import type { Ticket } from './agents.ts';
import type { Effort, ModelId } from './assistant.ts';
import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import type { BoardCalibration } from './evaluation.ts';
import type { ProfileId } from './strategies.ts';

/**
 * Claude as a research assistant (AG7, ADR 0098): a ticket's Why, and a profile's reviews. The
 * backend holds the key and decides what Claude reads; Claude changes nothing it explains.
 */

export type Why = Schemas['WhyOut'];
export type Review = Schemas['ReviewOut'];
export type Hypothesis = Schemas['HypothesisOut'];

function parseWhy(b: unknown): Why {
  if (!isRecord(b) || !('text' in b)) throw new Error('Unexpected why response');
  return b as unknown as Why;
}

function parseReview(b: unknown): Review {
  if (!isRecord(b) || !('summary' in b)) throw new Error('Unexpected review response');
  return b as unknown as Review;
}

const whyPath = (profile: ProfileId) => `/recommendations/${encodeURIComponent(profile)}/why`;

/** A ticket's explanation if one was made (null: none yet). */
export const useSavedWhy = (profile: ProfileId, boardModel: string, t: Ticket) =>
  useQuery({
    queryKey: ['why', profile, boardModel, t.symbol, t.time, t.action],
    queryFn: () => {
      const params = new URLSearchParams({
        board_model: boardModel,
        symbol: t.symbol,
        time: String(t.time),
        action: t.action,
      });
      return apiGet(`${whyPath(profile)}?${params.toString()}`, (b) =>
        b === null ? null : parseWhy(b),
      );
    },
    staleTime: Infinity,
  });

export const explainTicket = (
  profile: ProfileId,
  boardModel: string,
  ticket: Ticket,
  calibration: BoardCalibration | null,
) => apiPost(whyPath(profile), { board_model: boardModel, ticket, calibration }, parseWhy);

export const useReviews = (profile: ProfileId) =>
  useQuery({
    queryKey: ['reviews', profile],
    queryFn: () =>
      apiGet(`/reviews?profile=${encodeURIComponent(profile)}`, (b) => {
        if (!Array.isArray(b)) throw new Error('Unexpected reviews response');
        return b as Review[];
      }),
    // A hypothesis's walk moves on (or starts, once queued) in the background.
    refetchInterval: (q) =>
      q.state.data?.some((r) =>
        r.hypotheses.some((h) => h.status === 'walking' || h.status === 'waiting'),
      )
        ? 5_000
        : false,
  });

export const makeReview = (profile: ProfileId, model: ModelId, effort: Effort) =>
  apiPost(`/reviews/${encodeURIComponent(profile)}`, { model, effort }, parseReview);
