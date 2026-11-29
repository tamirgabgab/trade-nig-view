import { useQuery } from '@tanstack/react-query';

import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';

/**
 * The final models (P4 B7, ADR 0050): each profile's leaderboard, walked forward as a background
 * job on the backend; read again every second or two while it runs.
 */

export type ProfileId = Schemas['ProfileId'];
export type Leaderboard = Schemas['LeaderboardOut'];
export type LeaderboardConfig = Schemas['LeaderboardConfig'];
export type LeaderboardRun = Schemas['RunOut'];
export type LeaderboardRow = Schemas['RowOut'];
export type LeaderboardSide = LeaderboardRow['side'];

const POLL_MS = 1500;

const board = (body: unknown): Leaderboard => {
  if (!isRecord(body) || !('families' in body)) throw new Error('Unexpected leaderboard response');
  return body as unknown as Leaderboard;
};

const path = (profile: ProfileId) => `/leaderboard/${encodeURIComponent(profile)}`;

export const useLeaderboard = (profile: ProfileId) =>
  useQuery({
    queryKey: ['leaderboard', profile],
    queryFn: () => apiGet(path(profile), board),
    refetchInterval: (query) => (query.state.data?.run?.status === 'running' ? POLL_MS : false),
  });

/** Start the profile's run, or resume the last one if it stopped with the same choices. */
export const startLeaderboard = (profile: ProfileId, config: LeaderboardConfig) =>
  apiPost(`${path(profile)}/run`, config, (body) => {
    if (!isRecord(body) || !('status' in body)) throw new Error('Unexpected run response');
    return body as unknown as LeaderboardRun;
  });

export const stopLeaderboard = (profile: ProfileId) =>
  apiPost(`${path(profile)}/stop`, {}, () => null);

/** Run the row's model on the holdout (if not yet) and save it as "<Profile> — vN". */
export const saveLeaderboardModel = (profile: ProfileId, family: string, side: LeaderboardSide) =>
  apiPost(`${path(profile)}/save`, { family, side }, (body) => {
    if (!isRecord(body) || typeof body['name'] !== 'string') throw new Error('Unexpected save');
    return body as unknown as Schemas['SaveOut'];
  });
