import { BookOpen } from 'lucide-react';
import { useCallback } from 'react';

import { useLearnIndex, type LearnEntry } from '../api/lab.ts';
import { PAGE_PREFIX, useUiStore } from '../store/uiStore.ts';
import { SearchDialog } from './SearchDialog.tsx';
import { usePresence } from './usePresence.ts';

const group = (e: LearnEntry) =>
  e.kind === 'guide'
    ? 'Guide'
    : e.kind === 'concept'
      ? 'Concepts'
      : (e.categoryLabel ?? 'Indicators');

/** Every learn page (the guide's chapters, indicators by category, then concepts), searchable; a
 *  pick opens it. */
export function LearnIndexDialog() {
  const open = useUiStore((s) => s.modal === 'learnIndex');
  const closeModal = useUiStore((s) => s.closeModal);
  const openLearn = useUiStore((s) => s.openLearn);
  const pages = useLearnIndex().data;
  const search = useCallback(
    (query: string) => {
      const q = query.trim().toLowerCase();
      const hits = (pages ?? []).filter(
        (p) => q === '' || p.title.toLowerCase().includes(q) || p.slug.includes(q),
      );
      // The guide comes first, its chapters in their order.
      const groups = new Map<string, LearnEntry[]>(
        hits.some((p) => p.kind === 'guide') ? [['Guide', []]] : [],
      );
      for (const p of hits) groups.set(group(p), [...(groups.get(group(p)) ?? []), p]);
      return [...groups].map(([label, items]) => ({ label, items }));
    },
    [pages],
  );
  const { shown, attrs, key } = usePresence(open ? true : null);
  if (shown === null) return null;
  const close = () => {
    closeModal('learnIndex');
  };

  return (
    <SearchDialog
      key={key}
      title="Learn pages"
      icon={<BookOpen size={16} />}
      inputLabel="Page"
      listLabel="Learn pages"
      guide="guide-getting-started#help-inside-the-app"
      placeholder="e.g. RSI or combining"
      attrs={attrs}
      search={search}
      itemKey={(p) => p.slug}
      renderItem={(p) => <span>{p.title}</span>}
      onPick={(p) => {
        close();
        openLearn(`${PAGE_PREFIX}${p.slug}`);
      }}
      onClose={close}
      status={(_query, count) =>
        pages === undefined ? 'Loading the pages…' : count === 0 ? 'No page matches.' : null
      }
    />
  );
}
