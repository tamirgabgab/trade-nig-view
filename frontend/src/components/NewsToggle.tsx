import { Newspaper } from 'lucide-react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { IconButton } from './IconButton.tsx';

/** The legend's switch of the chart's marks under the unusual news bars (E9): Settings › Day
 *  trading › News › Show news marks, the same field (DEF8). */
export function NewsToggle({ className }: { className?: string | undefined }) {
  const marks = useSettingsStore((s) => s.news.marks);
  return (
    <IconButton
      className={className}
      label="News marks"
      tooltip={marks ? 'Hide the unusual news marks' : 'Mark the unusual news days'}
      icon={<Newspaper size={12} />}
      pressed={marks}
      onClick={() => {
        const { news, set } = useSettingsStore.getState();
        set({ news: { ...news, marks: !marks } });
      }}
    />
  );
}
