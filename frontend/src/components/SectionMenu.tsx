import { useEffect, useRef, useState } from 'react';

import {
  SECTION_TITLES,
  SECTIONS,
  sectionHeadingId,
  useStrategyStore,
  type SectionId,
} from '../store/strategyStore.ts';
import styles from './StrategySections.module.css';

/**
 * The Strategy tab's anchor menu (UX8): sticky at the top of the panel. An anchor unfolds its
 * section, scrolls to it and focuses its heading; the section in view is the current one.
 */
export function SectionMenu() {
  const nav = useRef<HTMLElement>(null);
  const [current, setCurrent] = useState<SectionId>('build');
  // The anchor clicked last: it stays current where its click left it, also while the panel is
  // scrolled to its end (a short last section cannot scroll up to the menu).
  const clicked = useRef<SectionId | null>(null);
  useEffect(() => {
    // The panel scrolls, not the window: scroll events do not bubble, so listen while capturing,
    // and only to the boxes that hold the menu.
    const onScroll = (e: Event) => {
      const box = e.target instanceof Document ? e.target.scrollingElement : e.target;
      if (!(box instanceof Element) || !box.contains(nav.current)) return;
      // Where an anchor's click puts its heading: the heading's own scroll margin (UI1).
      const top = box.getBoundingClientRect().top;
      const below = (id: SectionId) => {
        const heading = document.getElementById(sectionHeadingId(id));
        if (heading === null) return null;
        const margin = parseFloat(getComputedStyle(heading).scrollMarginTop) || 0;
        return heading.getBoundingClientRect().top - top - margin;
      };
      if (clicked.current !== null) {
        const at = below(clicked.current);
        const end = box.scrollTop + box.clientHeight >= box.scrollHeight - 1;
        if (end || (at !== null && Math.abs(at) <= 2)) return;
      }
      clicked.current = null;
      let inView: SectionId = 'build';
      let last = -Infinity;
      for (const id of SECTIONS) {
        const at = below(id);
        // Two sections side by side start on one line: the first of them.
        if (at !== null && at <= 8 && at > last) [inView, last] = [id, at];
      }
      setCurrent(inView);
    };
    document.addEventListener('scroll', onScroll, true);
    return () => {
      document.removeEventListener('scroll', onScroll, true);
    };
  }, []);
  // The current anchor stays in view in the row that scrolls sideways (UT1).
  useEffect(() => {
    nav.current
      ?.querySelector('[aria-current]')
      ?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [current]);
  const go = (id: SectionId) => {
    useStrategyStore.getState().setOpen(id, true);
    clicked.current = id;
    setCurrent(id);
    // After the unfolded section has rendered.
    requestAnimationFrame(() => {
      const heading = document.getElementById(sectionHeadingId(id));
      heading?.scrollIntoView({ block: 'start' });
      heading?.querySelector('button')?.focus({ preventScroll: true });
    });
  };
  return (
    <nav ref={nav} className={styles.menu} aria-label="Strategy sections">
      {SECTIONS.map((id) => (
        <button
          key={id}
          type="button"
          className={styles.anchor}
          aria-current={current === id ? 'location' : undefined}
          onClick={() => {
            go(id);
          }}
        >
          {SECTION_TITLES[id]}
        </button>
      ))}
    </nav>
  );
}
