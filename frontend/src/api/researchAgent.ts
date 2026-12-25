import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { ALERTS_KEY } from './alerts.ts';
import { apiGet, apiPost, apiPut, isRecord, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';

/**
 * The research agent (NT7, ADR 0170), `/api/research/agent`: a run searches a closed space of
 * conditions on a set and tests the best on a holdout the search never saw, as a background job;
 * its survivors are proposals, approved as NT2 watchers with an NT4 follow-up or dismissed (kept
 * in the log, and counted).
 */
export type AgentRequest = Schemas['AgentRequest'];
export type AgentRun = Schemas['AgentRun'];
export type AgentLog = Schemas['AgentLog'];
export type Proposal = Schemas['Proposal'];
export type Evidence = Schemas['ProposalEvidence'];
export type AgentSample = Schemas['Sample'];
export type Template = AgentRequest['templates'] extends (infer T)[] | undefined ? T : never;

export const AGENT_LOG_KEY = ['research-agent'];

function parseRun(body: unknown): AgentRun {
  if (isRecord(body) && typeof body['id'] === 'string' && isRecord(body['request']))
    return body as unknown as AgentRun; // the server's model, served as typed
  throw new Error('Unexpected /api/research/agent response');
}

/** Run the agent in the background: its progress as it moves, Stop through the signal. */
export const runAgent = (request: AgentRequest, watch: JobWatch) =>
  runJob('/research/agent', request, '/research/agent/jobs', parseRun, watch);

/** The log; `every` ms polls it (XY11: a chat's run card while its run is on). */
export function useAgentLog(every: number | false = false) {
  return useQuery({
    queryKey: AGENT_LOG_KEY,
    refetchInterval: every,
    queryFn: ({ signal }) =>
      apiGet(
        '/research/agent/log',
        (b) => {
          if (isRecord(b) && Array.isArray(b['runs']) && Array.isArray(b['proposals']))
            return b as unknown as AgentLog; // the server's model, served as typed
          throw new Error('Unexpected /api/research/agent/log response');
        },
        { signal },
      ),
  });
}

export type Decision = Schemas['ProposalDecision'];

const proposalPath = (id: string) => `/research/agent/proposals/${encodeURIComponent(id)}`;

/** Approve (a watcher), Dismiss (with why, BT4), or an approved one back to proposed (XY11's
 *  Undo). */
export const decideProposal = (id: string, decision: Decision) =>
  apiPut(proposalPath(id), decision, (b) => b as Proposal);

/** Approve (a watcher with a follow-up plan) or Dismiss a proposal. */
export function useDecide() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: Decision }) =>
      decideProposal(id, decision),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: AGENT_LOG_KEY });
      void client.invalidateQueries({ queryKey: ALERTS_KEY });
    },
  });
}

/** Test as a strategy (BT4): the proposal's rule on the Position leaderboard, beside its families. */
export function useTestProposal() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiPost(`${proposalPath(id)}/test`, {}, (b) => b as Proposal),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: AGENT_LOG_KEY });
      void client.invalidateQueries({ queryKey: ['leaderboard', 'position'] });
    },
  });
}
