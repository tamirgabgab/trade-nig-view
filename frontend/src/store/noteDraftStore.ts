import { create } from 'zustand';

import type { JournalDay } from '../api/journal.ts';

/** The day notes written and not saved yet (WV6), by day, each with the saved note it started
 *  from: going to another day and back finds the text as it was left. For this session only. */
export type NoteDrafts = Record<string, { base: JournalDay | undefined; text: string } | undefined>;

export const useNoteDrafts = create<NoteDrafts>()(() => ({}));
