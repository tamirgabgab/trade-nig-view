import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { useSettingsStore } from '../store/settingsStore.ts';
import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';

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
  const settle = () => client.invalidateQueries({ queryKey: KEY });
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
