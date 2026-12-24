import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { CALCULATIONS_DEFAULTS } from '../store/calcSettings.ts';
import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { JOURNAL_DEFAULTS } from '../components/journalView.ts';
import { apiGet, apiPost, apiPut, isRecord, type Schemas } from './client.ts';
import { settled } from './settled.ts';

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
export type JournalLessons = Schemas['JournalLessons'];
/** A tag's or a strategy's row of the lessons. */
export type LessonComparison = Omit<Schemas['TagLesson'], 'tag'>;
export type PaperLessons = Schemas['PaperLessons'];

const KEY = ['journal'];

function need(body: unknown, key: string): object {
  if (!isRecord(body) || !(key in body)) throw new Error('Unexpected journal response');
  return body;
}

/**
 * The lessons' family test (LP4, ADR 0153): Settings › Quant's FDR level and method and
 * Settings › Calculations' draws and seed, each only when it is not the default (DEF6's rule,
 * so the journal's request reads as before LP4), with the decisions a tag needs.
 */
function useFamily(): Record<string, string> {
  const minTag = useSettingsStore((s) => s.journal.min_tag);
  const { fdr_q, fdr_method } = useSettingsStore((s) => s.quant);
  const { draws, seed } = useSettingsStore((s) => s.calculations);
  const all: [string, string | number, string | number][] = [
    ['min_tag', minTag, JOURNAL_DEFAULTS.min_tag],
    ['q', fdr_q, QUANT_DEFAULTS.fdr_q],
    ['method', fdr_method, QUANT_DEFAULTS.fdr_method],
    ['draws', draws, CALCULATIONS_DEFAULTS.draws],
    ['seed', seed, CALCULATIONS_DEFAULTS.seed],
  ];
  return Object.fromEntries(all.filter(([, v, d]) => v !== d).map(([k, v]) => [k, String(v)]));
}

/** The journal scored by Settings › Day trading › Journal, its intervals at DT1's confidence,
 *  with its lessons (LP4). */
export function useJournal(enabled = true) {
  const knobs = useSettingsStore((s) => s.journal);
  const confidence = useSettingsStore((s) => s.setupHistory.confidence);
  const query = new URLSearchParams({
    bins: String(knobs.bins),
    min_bin: String(knobs.min_bin),
    min_brier: String(knobs.min_brier),
    confidence: String(confidence),
    ...useFamily(),
  });
  return useQuery({
    queryKey: [...KEY, query.toString()],
    queryFn: () => apiGet(`/journal?${query.toString()}`, (b) => need(b, 'entries') as Journal),
    enabled,
  });
}

/** The paper trades' lessons by strategy (LP4): every account's journal, as the tags'. */
export function usePaperLessons() {
  const confidence = useSettingsStore((s) => s.setupHistory.confidence);
  const query = new URLSearchParams({ confidence: String(confidence), ...useFamily() });
  return useQuery({
    queryKey: ['paper-lessons', query.toString()],
    queryFn: () =>
      apiGet(`/accounts/lessons?${query.toString()}`, (b) => need(b, 'trades') as PaperLessons),
  });
}

/** Record a decision, add a note, void one; each refreshes the journal. */
export function useJournalActions() {
  const client = useQueryClient();
  const settle = settled(async () => {
    await client.invalidateQueries({ queryKey: KEY });
    await client.invalidateQueries({ queryKey: TAGS }); // a recorded decision's tags count
  });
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
  const settle = settled(async () => {
    await client.invalidateQueries({ queryKey: TAGS });
    await client.invalidateQueries({ queryKey: KEY });
  });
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

/** The journal's daily notes (XY4, ADR 0175): a few lines per calendar day, apart from the
 *  decisions (a note changes no number). */
export type JournalDay = Schemas['JournalDay'];
const DAYS = ['journal-days'];

export function useJournalDays() {
  return useQuery({
    queryKey: DAYS,
    queryFn: () =>
      apiGet('/journal/days', (b) => {
        if (!isRecord(b) || !Array.isArray(b['days'])) throw new Error('Unexpected notes response');
        return b['days'] as JournalDay[];
      }),
  });
}

/** Save a day's note (empty text deletes it); the list is read again after. */
export function useSaveJournalDay() {
  const client = useQueryClient();
  return async (day: string, revision: number, text: string): Promise<JournalDay> => {
    const saved = await apiPut(`/journal/days/${day}`, { revision, text }, (b) => {
      if (!isRecord(b) || typeof b['day'] !== 'string') throw new Error('Unexpected note response');
      return b as unknown as JournalDay;
    });
    await client.invalidateQueries({ queryKey: DAYS });
    return saved;
  };
}
