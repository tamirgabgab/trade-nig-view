import { useEffect, useRef, useState } from 'react';

import { AnchorRow, type Anchor } from '../components/AnchorRow.tsx';
import styles from './Portfolio.module.css';

/** The sections of a tab as they are drawn now, without the headings of a dialog open over it. */
const sectionsIn = (panel: Element): Anchor[] =>
  [...panel.querySelectorAll<HTMLElement>('section h2')]
    .filter((heading) => heading.closest('[role$="dialog"]') === null)
    .map((heading) => ({
      title: heading.closest('section')?.getAttribute('aria-label') ?? '',
      heading: () => heading,
    }));

/** A long tab's sections in a row that stays while it scrolls (UI2). They are read from the tab
 *  itself: many wait for their numbers, or are there only with something to show. */
export function SectionJumps({ tab }: { tab: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [anchors, setAnchors] = useState<Anchor[]>([]);
  useEffect(() => {
    const panel = ref.current?.parentElement;
    if (panel == null) return;
    const read = () => {
      const now = sectionsIn(panel);
      setAnchors((had) =>
        had.length === now.length && had.every((a, i) => a.heading() === now[i]?.heading())
          ? had
          : now,
      );
    };
    read();
    const watch = new MutationObserver(read);
    watch.observe(panel, { childList: true, subtree: true });
    return () => {
      watch.disconnect();
    };
  }, []);
  return (
    <div ref={ref} className={styles.jumps}>
      {anchors.length > 1 && <AnchorRow label={`${tab} sections`} anchors={anchors} />}
    </div>
  );
}
