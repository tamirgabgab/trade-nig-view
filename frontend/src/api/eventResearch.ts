import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { ALERTS_KEY, type Alert } from './alerts.ts';
import { apiDelete, apiGet, apiPost, apiPut, isRecord, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';
import { settled } from './settled.ts';

/**
 * The first research (NT5, ADR 0168), `/api/research/events`: "what happened after X?" on a set
 * of symbols, as a background job cached by its inputs; studies saved by name; Watch this turns
 * a studied condition into an NT2 watcher with its NT4 follow-up plan.
 */
export type EventStudyRequest = Schemas['EventStudyRequest'];
export type StudyResult = Schemas['StudyResult'];
export type HorizonStats = Schemas['HorizonStats'];
export type Occurrence = Schemas['Occurrence'];
export type SavedStudy = Schemas['SavedStudy'];

const SAVED_KEY = ['event-studies'];

function parseResult(body: unknown): StudyResult {
  if (isRecord(body) && typeof body['id'] === 'string' && Array.isArray(body['variants']))
    return body as unknown as StudyResult; // the server's model, served as typed
  throw new Error('Unexpected /api/research/events response');
}

/** Run a study in the background: its progress as it moves, Stop through the signal. */
export const runEventStudy = (request: EventStudyRequest, watch: JobWatch) =>
  runJob('/research/events', request, '/research/events/jobs', parseResult, watch);

export function useSavedStudies() {
  return useQuery({
    queryKey: SAVED_KEY,
    queryFn: ({ signal }) =>
      apiGet(
        '/research/events/saved',
        (b) => {
          if (Array.isArray(b)) return b as SavedStudy[]; // the server's model, served as typed
          throw new Error('Unexpected /api/research/events/saved response');
        },
        { signal },
      ),
  });
}

const savedPath = (name: string) => `/research/events/saved/${encodeURIComponent(name)}`;

export const loadStudy = (name: string) => apiGet(savedPath(name), parseResult);

export function useStudyActions() {
  const client = useQueryClient();
  const reload = settled(() => client.invalidateQueries({ queryKey: SAVED_KEY }));
  const save = useMutation({
    mutationFn: ({ name, id }: { name: string; id: string }) =>
      apiPut(savedPath(name), { id }, (b) => b as SavedStudy),
    onSettled: reload,
  });
  const remove = useMutation({
    mutationFn: (name: string) => apiDelete(savedPath(name)),
    onSettled: reload,
  });
  const watch = useMutation({
    mutationFn: (body: Schemas['WatchStudy']) =>
      apiPost('/research/events/watch', body, (b) => b as Alert),
    onSettled: settled(() => client.invalidateQueries({ queryKey: ALERTS_KEY })),
  });
  return { save, remove, watch };
}
