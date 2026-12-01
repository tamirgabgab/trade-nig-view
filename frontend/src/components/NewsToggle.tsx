import { Newspaper } from 'lucide-react';

import { useNewsStore } from '../store/newsStore.ts';
import { IconButton } from './IconButton.tsx';

/** The legend's switch of the chart's marks under the unusual news bars (E9). */
export function NewsToggle({ className }: { className?: string | undefined }) {
  const marks = useNewsStore((s) => s.marks);
  return (
    <IconButton
      className={className}
      label="News marks"
      tooltip={marks ? 'Hide the unusual news marks' : 'Mark the unusual news days'}
      icon={<Newspaper size={12} />}
      pressed={marks}
      onClick={() => {
        useNewsStore.getState().setMarks(!marks);
      }}
    />
  );
}
