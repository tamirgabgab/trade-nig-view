import { keepPreviousData, useQuery } from '@tanstack/react-query';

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

export const POLL_MS = 1500;

const board = (body: unknown): Leaderboard => {
  if (!isRecord(body) || !('families' in body)) throw new Error('Unexpected leaderboard response');
  return body as unknown as Leaderboard;
};

const path = (profile: ProfileId) => `/leaderboard/${encodeURIComponent(profile)}`;

/** `sector`: the run's rows read on that sector's symbols only (E4); nothing runs again. */
export const useLeaderboard = (profile: ProfileId, sector: string | null = null) =>
  useQuery({
    queryKey: ['leaderboard', profile, sector],
    queryFn: () =>
      apiGet(
        path(profile) + (sector === null ? '' : `?sector=${encodeURIComponent(sector)}`),
        board,
      ),
    placeholderData: keepPreviousData,
    // While any profile's run goes on: this one's progress, or the moment the other one ends.
    refetchInterval: (query) => (query.state.data?.running ? POLL_MS : false),
    refetchIntervalInBackground: true, // its end is told while the window is hidden (FL1)
  });

/** Start the profile's run, or resume the last one if it stopped with the same choices. */
export const startLeaderboard = (profile: ProfileId, config: LeaderboardConfig) =>
  apiPost(`${path(profile)}/run`, config, (body) => {
    if (!isRecord(body) || !('status' in body)) throw new Error('Unexpected run response');
    return body as unknown as LeaderboardRun;
  });

export const stopLeaderboard = (profile: ProfileId) =>
  apiPost(`${path(profile)}/stop`, {}, () => null);

/** Run the row's model on the holdout (if not yet) and save it as "<Profile> — vN · <side>". */
export const saveLeaderboardModel = (profile: ProfileId, family: string, side: LeaderboardSide) =>
  apiPost(`${path(profile)}/save`, { family, side }, (body) => {
    if (!isRecord(body) || typeof body['name'] !== 'string') throw new Error('Unexpected save');
    return body as unknown as Schemas['SaveOut'];
  });

export type Passport = Schemas['Passport'];
export type PassportTest = Schemas['PassportTest'];
export type PassportRun = Schemas['PassportRun'];
/** The board or robustness check running. */
export type Running = Schemas['RunKey'];

export const passportRun = (body: unknown): PassportRun => {
  if (!isRecord(body) || !('status' in body)) throw new Error('Unexpected passport response');
  return body as unknown as PassportRun;
};

/** The row's robustness tests (BT3), in the background; kept with it and the models saved from it. */
export const startPassport = (
  profile: ProfileId,
  family: string,
  side: LeaderboardSide,
  keep_pct: number,
) => apiPost(`${path(profile)}/passport`, { family, side, keep_pct }, passportRun);

export const stopPassport = () => apiPost('/passport/stop', {}, () => null);

export type ProposeFamilies = Schemas['ProposeRequest'];

/** Claude's families for the profile: added to its leaderboard (Run then walks the new ones). */
export const proposeFamilies = (profile: ProfileId, body: ProposeFamilies) =>
  apiPost(`${path(profile)}/propose`, body, (b) => {
    if (!isRecord(b) || !Array.isArray(b['families'])) throw new Error('Unexpected answer');
    return b as unknown as Schemas['ProposeOut'];
  });

/** Remove a family Claude or the research agent added (and its rows from the last run); why goes
 *  into the failure log (BT4). */
export const removeFamily = (profile: ProfileId, id: string, reason: string) =>
  apiGet(
    `${path(profile)}/families/${encodeURIComponent(id)}?${new URLSearchParams({ reason }).toString()}`,
    () => null,
    { method: 'DELETE' },
  );
