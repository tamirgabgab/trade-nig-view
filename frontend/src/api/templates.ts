import { useQuery } from '@tanstack/react-query';

import {
  intervalDoc,
  isParamValue,
  stylesDoc,
  stylesOf,
  type OutputStyle,
} from '../store/indicatorStore.ts';
import { apiDelete, apiGet, apiPost, apiPut, isRecord } from './client.ts';
import { isHigherInterval, type HigherInterval, type Params } from './indicators.ts';

/** One indicator of a template (LP6, ADR 0156): every param, as saved, and its look. */
export interface TemplateItem {
  id: string;
  /** The indicator's registry version when saved. */
  version: number;
  params: Params;
  styles: Record<string, OutputStyle>;
  visible: boolean;
  /** Its pane's height factor; null: the chart's default. */
  paneStretch: number | null;
  /** Its own interval (LP8); unset: the chart's. */
  interval?: HigherInterval;
}

export interface Template {
  name: string;
  revision: number;
  items: TemplateItem[];
  /** Why it cannot be applied today (empty: it can). */
  problems: string[];
}

/** A template as the export file and an Undo carry it. */
export interface NamedTemplate {
  name: string;
  items: TemplateItem[];
}

export const TEMPLATES_KEY = ['templates'] as const;
const path = (name: string) => `/templates/${encodeURIComponent(name)}`;

function parseItem(raw: unknown): TemplateItem | null {
  if (!isRecord(raw) || typeof raw['id'] !== 'string' || typeof raw['version'] !== 'number') {
    return null;
  }
  const params: Params = {};
  if (isRecord(raw['params'])) {
    for (const [k, v] of Object.entries(raw['params'])) if (isParamValue(v)) params[k] = v;
  }
  const stretch = raw['pane_stretch'];
  const interval = raw['interval'];
  return {
    id: raw['id'],
    version: raw['version'],
    params,
    styles: stylesOf(raw['styles']),
    visible: raw['visible'] !== false,
    paneStretch: typeof stretch === 'number' ? stretch : null,
    ...(isHigherInterval(interval) ? { interval } : {}),
  };
}

/** A template from the API or an export file (unreadable items dropped); null if no name. */
export function parseTemplate(raw: unknown): Template | null {
  if (!isRecord(raw) || typeof raw['name'] !== 'string' || !Array.isArray(raw['items'])) {
    return null;
  }
  const problems = Array.isArray(raw['problems']) ? (raw['problems'] as unknown[]) : [];
  return {
    name: raw['name'],
    revision: typeof raw['revision'] === 'number' ? raw['revision'] : 0,
    items: (raw['items'] as unknown[]).flatMap((i) => parseItem(i) ?? []),
    problems: problems.filter((p): p is string => typeof p === 'string'),
  };
}

/** A name the backend takes (`DocumentName`): 1 to 60 characters, no "/" or control
 *  characters, not only dots. */
const nameOk = (name: string) => {
  const t = name.trim();
  return t !== '' && t.length <= 60 && !/[/\p{Cc}]/u.test(t) && !/^\.+$/.test(t);
};

/** A settings file's templates (LP6): the ones with a valid name and at least one readable item,
 *  and how many others were left out; null for a file without templates (any from before). */
export function fileTemplates(file: unknown): { templates: Template[]; dropped: number } | null {
  const raw = isRecord(file) ? file['templates'] : undefined;
  if (!Array.isArray(raw)) return null;
  const templates = (raw as unknown[])
    .flatMap((t) => parseTemplate(t) ?? [])
    .filter((t) => nameOk(t.name) && t.items.length > 0);
  return { templates, dropped: raw.length - templates.length };
}

function parseList(body: unknown): Template[] {
  if (!isRecord(body) || !Array.isArray(body['templates'])) {
    throw new Error('Unexpected templates response');
  }
  return (body['templates'] as unknown[]).flatMap((t) => parseTemplate(t) ?? []);
}

function parseOne(body: unknown): Template {
  const template = parseTemplate(body);
  if (template === null) throw new Error('Unexpected template response');
  return template;
}

/** The API's form of the items (snake_case). */
export const itemsDoc = (items: readonly TemplateItem[]) =>
  items.map((i) => ({
    id: i.id,
    version: i.version,
    params: i.params,
    styles: stylesDoc(i.styles),
    visible: i.visible,
    pane_stretch: i.paneStretch,
    ...intervalDoc(i.interval),
  }));

/** The templates for an export file: each one's name and items. */
export const namedDoc = (templates: readonly NamedTemplate[]) =>
  templates.map((t) => ({ name: t.name, items: itemsDoc(t.items) }));

export const fetchTemplates = (signal?: AbortSignal) =>
  apiGet('/templates', parseList, signal === undefined ? undefined : { signal });

/** Every template, by name, each with its problems. */
export function useTemplates() {
  return useQuery({
    queryKey: TEMPLATES_KEY,
    queryFn: ({ signal }) => fetchTemplates(signal),
    staleTime: Infinity,
  });
}

export const saveTemplate = (name: string, revision: number, items: readonly TemplateItem[]) =>
  apiPut(path(name), { revision, items: itemsDoc(items) }, parseOne);

export const renameTemplate = (name: string, to: string, revision: number) =>
  apiPost(`${path(name)}/rename`, { name: to, revision }, parseOne);

export const deleteTemplate = (name: string, revision: number) => apiDelete(path(name), revision);

/** Put these templates in, merged by name (an import, an Undo); every template after it. */
export const importTemplates = (templates: readonly NamedTemplate[]) =>
  apiPost('/templates/import', { templates: namedDoc(templates) }, parseList);
