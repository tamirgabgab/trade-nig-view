import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { useSettingsStore } from '../store/settingsStore.ts';
import { apiGet, apiPost, apiPut, isRecord, type Schemas } from './client.ts';

/**
 * The decision journal (DT13, ADR 0133): the user's own decisions with every input frozen at the
 * moment, their outcomes joined once by DT1's rule, and the calibration of the user's confidence
 * against DT11's model and a constant. Append-only: a note or a void adds a line, nothing changes.
 */
export type DecisionIn = Schemas['DecisionIn'];
export type DecisionRecord = Schemas['DecisionRecord'];
export type Journal = Schemas['JournalResponse'];
export type JournalEntry = Schemas['JournalEntry'];
export type JournalDiagram = Schemas['JournalDiagram'];
export type JournalGroup = Schemas['JournalGroup'];
export type OddsIn = Schemas['OddsIn'];

const KEY = ['journal'];

function need(body: unknown, key: string): object {
  if (!isRecord(body) || !(key in body)) throw new Error('Unexpected journal response');
  return body;
}

/** The journal scored by Settings › Day trading › Journal, its intervals at DT1's confidence. */
export function useJournal(enabled = true) {
  const knobs = useSettingsStore((s) => s.journal);
  const confidence = useSettingsStore((s) => s.setupHistory.confidence);
  const query = new URLSearchParams({
    bins: String(knobs.bins),
    min_bin: String(knobs.min_bin),
    min_brier: String(knobs.min_brier),
    confidence: String(confidence),
  });
  return useQuery({
    queryKey: [...KEY, query.toString()],
    queryFn: () => apiGet(`/journal?${query.toString()}`, (b) => need(b, 'entries') as Journal),
    enabled,
  });
}

/** Record a decision, add a note, void one; each refreshes the journal. */
export function useJournalActions() {
  const client = useQueryClient();
  const settle = async () => {
    await client.invalidateQueries({ queryKey: KEY });
    await client.invalidateQueries({ queryKey: TAGS }); // a recorded decision's tags count
  };
  const record = useMutation({
    mutationFn: (d: DecisionIn) => apiPost('/journal', d, (b) => need(b, 'time') as DecisionRecord),
    onSettled: settle,
  });
  const addLine = (kind: 'note' | 'void', id: string, text: string) =>
    apiPost(`/journal/${encodeURIComponent(id)}/${kind}`, { text }, () => undefined);
  const note = useMutation({
    mutationFn: ({ id, text }: { id: string; text: string }) => addLine('note', id, text),
    onSettled: settle,
  });
  const voidIt = useMutation({
    mutationFn: ({ id, text }: { id: string; text: string }) => addLine('void', id, text),
    onSettled: settle,
  });
  return { record, note, void: voidIt };
}

/** The journal's tags (LP3, ADR 0151): setup, mistake and emotion, each a list the user edits. */
export type JournalTag = Schemas['TagOut'];
export type TagGroup = JournalTag['group'];
export type DeletedTag = Schemas['DeletedTag'];
export const TAG_GROUPS: readonly [TagGroup, string][] = [
  ['setup', 'Setup'],
  ['mistake', 'Mistake'],
  ['emotion', 'Emotion'],
];

const TAGS = ['journal-tags'];

export function useJournalTags() {
  return useQuery({
    queryKey: TAGS,
    queryFn: () =>
      apiGet('/journal/tags', (b) => {
        if (!Array.isArray(b)) throw new Error('Unexpected tags response');
        return b as JournalTag[];
      }),
  });
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});

/** Create (or put back), rename and delete a tag; set a decision's. Each refreshes both lists. */
export function useTagActions() {
  const client = useQueryClient();
  const settle = async () => {
    await client.invalidateQueries({ queryKey: TAGS });
    await client.invalidateQueries({ queryKey: KEY });
  };
  const asTag = (b: unknown) => need(b, 'id') as JournalTag;
  const create = useMutation({
    mutationFn: (t: { group: TagGroup; name: string; decisions?: string[] }) =>
      apiPost('/journal/tags', t, asTag),
    onSettled: settle,
  });
  const rename = useMutation({
    mutationFn: ({ id, name }: { id: number; name: string }) =>
      apiGet(`/journal/tags/${String(id)}`, asTag, json('PATCH', { name })),
    onSettled: settle,
  });
  const remove = useMutation({
    mutationFn: (id: number) =>
      apiGet(`/journal/tags/${String(id)}`, (b) => need(b, 'tag') as DeletedTag, json('DELETE')),
    onSettled: settle,
  });
  const setFor = useMutation({
    mutationFn: ({ id, tags }: { id: string; tags: number[] }) =>
      apiPut(`/journal/${encodeURIComponent(id)}/tags`, { tags }, () => undefined),
    onSettled: settle,
  });
  return { create, rename, remove, setFor };
}
