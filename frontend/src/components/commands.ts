/** One entry of the Ctrl+K command palette. */
export interface Command {
  id: string;
  group: string;
  label: string;
  /** Short text on the right (ticker, shortcut, state). */
  hint?: string | undefined;
  /** A second line, muted (what a calculation used). */
  detail?: string;
  /** Extra words the search matches (full names, synonyms). */
  keywords?: string;
  /** Listed before anything is typed (UX5). */
  featured?: boolean;
  run: () => void;
}

/** Most entries shown at once (the list scrolls; typing narrows it). */
export const MAX_RESULTS = 60;

/** The groups after the symbols and the actions, in this order (WV3, ADR 0263): the symbols' pages
 *  (WV7), where things are, then what the user saved. */
export const LATER_GROUPS = [
  'Symbol pages',
  'Tabs',
  'Settings',
  'Notes',
  'Watchers',
  'Saved screens',
  'Saved runs',
  'Layouts',
  'Watchlists',
  'Saved expressions',
] as const;
/** Most entries of each of them, so a broad word does not push the next group far down. */
export const MAX_LATER = 10;

const LATER: readonly string[] = LATER_GROUPS;

/** Lower case; a typed ' finds a ’ and the other way round. */
export const plain = (text: string) => text.toLowerCase().replaceAll('’', "'");

/**
 * Commands matching every word of `query` (in label, hint or keywords, any case), best first:
 * label starts with the query, then a word of the label starts with it, then anything else.
 * Within a rank the original order (and so the groups) is kept. The later groups follow, each
 * ranked by itself. `recent`: the ids run last.
 */
export function filterCommands(
  commands: readonly Command[],
  query: string,
  recent: readonly string[] = [],
): Command[] {
  const q = plain(query.trim());
  // Nothing typed (UX5): what ran last, as it is now (FL1, ADR 0245), the views and the learn
  // index, then the chart's actions; the long lists (intervals, symbols, indicators, learn pages)
  // wait for a word.
  if (q === '') {
    const last = recent.flatMap((id) => commands.find((c) => c.id === id) ?? []);
    const featured = commands.filter((c) => c.featured === true && !recent.includes(c.id));
    return [
      ...last.map((c) => ({ ...c, group: 'Recent', hint: c.hint ?? c.group })),
      ...featured.filter((c) => c.group === 'View'),
      ...featured.filter((c) => c.group !== 'View'),
    ];
  }
  const words = q.split(/\s+/);
  // The first list holds every group that is not a later one.
  const lists: { command: Command; rank: number }[][] = [[], ...LATER.map(() => [])];
  for (const command of commands) {
    const label = plain(command.label);
    const text = `${label} ${plain(`${command.hint ?? ''} ${command.keywords ?? ''}`)}`;
    if (!words.every((w) => text.includes(w))) continue;
    const rank = label.startsWith(q) ? 0 : ` ${label}`.includes(` ${q}`) ? 1 : 2;
    lists[LATER.indexOf(command.group) + 1]?.push({ command, rank });
  }
  return lists.flatMap((list, i) =>
    list
      .sort((a, b) => a.rank - b.rank) // stable: the original order within a rank
      .slice(0, i === 0 ? MAX_RESULTS : MAX_LATER)
      .map((r) => r.command),
  );
}
