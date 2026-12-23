import { checked, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';
import { sameRule, useRuleQuery } from './ruleQuery.ts';

/**
 * A watcher's state machine on a symbol (LK15, ADR 0242), `POST /api/machine`: its state after each
 * bar's close and how often each state and row was reached; and `POST /api/machine/followed`, what
 * followed each state, a background job on the Event study's engine. A saved watcher's machine or
 * a draft's.
 */
export type MachineRead = Schemas['MachineResponse'];
export type MachineBody = Schemas['MachineRequest'];
export type Coverage = Schemas['Coverage'];
export type StateCover = Schemas['StateCover'];
export type FollowedBody = Schemas['FollowedRequest'];
export type Followed = Schemas['MachineFollowed'];

/** The machine of `body` on its window of bars; the answer before stays until this one is in. */
export const useMachine = (body: MachineBody | null, live: boolean) =>
  useRuleQuery<MachineBody, MachineRead>('/machine', body, {
    live,
    has: 'coverage',
    keeps: (before, now) => before.symbol === now.symbol,
    step: sameRule,
  });

/** Measure what followed: its progress as it moves, Stop through the signal. */
export const measureFollowed = (body: FollowedBody, watch: JobWatch) =>
  runJob(
    '/machine/followed',
    body,
    '/machine/followed/jobs',
    (got) => checked(got, 'coverage', 'answer') as Followed,
    watch,
  );
