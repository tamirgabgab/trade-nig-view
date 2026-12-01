import type { IndicatorInfo } from '../api/indicators.ts';
import { isBareKeyOutsideField } from './keyTarget.ts';

export interface IndicatorGroup {
  label: string;
  indicators: IndicatorInfo[];
}

function rank(spec: IndicatorInfo, q: string): number {
  const short = spec.shortName.toLowerCase();
  const name = spec.name.toLowerCase();
  if (short === q || spec.id === q) return 0;
  if (short.startsWith(q) || name.startsWith(q)) return 1;
  if (name.split(/[\s()/-]+/).some((word) => word.startsWith(q))) return 2;
  if (name.includes(q) || spec.description.toLowerCase().includes(q)) return 3;
  return -1;
}

/** What the dialog's left column picks (ADR 0076): everything, the favourites, the recently
 *  added, or one of the registry's categories (its id). */
export type Section = 'all' | 'favourites' | 'recent' | (string & {});

export interface Picks {
  favourites: readonly string[];
  /** Most recent first. */
  recent: readonly string[];
}

/** The registry's categories in the order they first appear, with their names and counts. */
export function categories(
  specs: readonly IndicatorInfo[],
): { id: string; label: string; count: number }[] {
  const out = new Map<string, { id: string; label: string; count: number }>();
  for (const spec of specs) {
    const entry = out.get(spec.category) ?? {
      id: spec.category,
      label: spec.categoryLabel,
      count: 0,
    };
    entry.count += 1;
    out.set(spec.category, entry);
  }
  return [...out.values()];
}

/**
 * Registry entries of `section` matching `query` (short name, name or description). Grouped by
 * category in the registry's order, except that the group holding the best match comes first
 * ("rsi" lists RSI before EMA, whose description says "Recursive"); within a group, better
 * matches first, then by name. Favourites are one group; the recently added keep their order.
 */
export function searchIndicators(
  specs: readonly IndicatorInfo[],
  query: string,
  section: Section = 'all',
  picks: Picks = { favourites: [], recent: [] },
): IndicatorGroup[] {
  const q = query.trim().toLowerCase();
  const ranked = (pool: readonly IndicatorInfo[]) =>
    pool.map((spec) => ({ spec, rank: q === '' ? 0 : rank(spec, q) })).filter((m) => m.rank >= 0);
  if (section === 'recent') {
    const hits = ranked(picks.recent.flatMap((id) => specs.filter((s) => s.id === id)));
    return hits.length === 0
      ? []
      : [{ label: 'Recently used', indicators: hits.map((m) => m.spec) }];
  }
  const pool =
    section === 'all'
      ? specs
      : section === 'favourites'
        ? specs.filter((s) => picks.favourites.includes(s.id))
        : specs.filter((s) => s.category === section);
  const groups = new Map<string, { spec: IndicatorInfo; rank: number }[]>();
  for (const m of ranked(pool)) {
    const label = section === 'favourites' ? 'Favourites' : m.spec.categoryLabel;
    groups.set(label, [...(groups.get(label) ?? []), m]);
  }
  return [...groups]
    .map(([label, matches]) => {
      matches.sort((a, b) => a.rank - b.rank || a.spec.name.localeCompare(b.spec.name));
      return { label, indicators: matches.map((m) => m.spec), best: matches[0]?.rank ?? 0 };
    })
    .sort((a, b) => a.best - b.best)
    .map(({ label, indicators }) => ({ label, indicators }));
}

/** True for a plain `/` typed outside a text field (opens the indicators dialog). */
export function opensIndicators(event: KeyboardEvent): boolean {
  return event.key === '/' && isBareKeyOutsideField(event);
}
