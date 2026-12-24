import { useEffect, useRef, useState } from 'react';

import styles from './Sections.module.css';

/** A section of the page: its name in the row and its heading, null while it is not drawn. */
export interface Anchor {
  title: string;
  heading: () => HTMLElement | null;
}

/**
 * A long page's sections in one row (UX8, UI2), sticky at the top of what scrolls. An anchor
 * scrolls to its section and focuses its heading; the section in view is the current one.
 */
export function AnchorRow({
  label,
  anchors,
  onGo,
}: {
  label: string;
  /** In the page's order; the same array while they are the same sections. */
  anchors: readonly Anchor[];
  /** Before the scroll: what unfolds the section. */
  onGo?: (title: string) => void;
}) {
  const nav = useRef<HTMLElement>(null);
  const [inView, setInView] = useState<string | null>(null);
  const current = anchors.some((a) => a.title === inView) ? inView : anchors[0]?.title;
  // An anchor was clicked: it stays current until the user scrolls, also where a short last section
  // cannot come up to the row, or numbers that arrive above it move the page.
  const clicked = useRef(false);
  useEffect(() => {
    // A panel scrolls, not the window: scroll events do not bubble, so listen while capturing,
    // and only to the boxes that hold the row.
    const onScroll = (e: Event) => {
      if (clicked.current) return;
      const box = e.target instanceof Document ? e.target.scrollingElement : e.target;
      if (!(box instanceof Element) || !box.contains(nav.current)) return;
      // Where an anchor's click puts its heading: the heading's own scroll margin (UI1).
      const top = box.getBoundingClientRect().top;
      let found = anchors[0]?.title ?? null;
      let last = -Infinity;
      for (const anchor of anchors) {
        const heading = anchor.heading();
        if (heading === null) continue;
        const margin = parseFloat(getComputedStyle(heading).scrollMarginTop) || 0;
        const at = heading.getBoundingClientRect().top - top - margin;
        // Two sections side by side start on one line: the first of them.
        if (at <= 8 && at > last) [found, last] = [anchor.title, at];
      }
      setInView(found);
    };
    document.addEventListener('scroll', onScroll, true);
    return () => {
      document.removeEventListener('scroll', onScroll, true);
    };
  }, [anchors]);
  useEffect(() => {
    const byUser = () => {
      clicked.current = false;
    };
    const inputs = ['wheel', 'touchmove', 'pointerdown', 'keydown'];
    for (const input of inputs) document.addEventListener(input, byUser, true);
    return () => {
      for (const input of inputs) document.removeEventListener(input, byUser, true);
    };
  }, []);
  // The current anchor stays in view in the row that scrolls sideways (UT1).
  useEffect(() => {
    nav.current
      ?.querySelector('[aria-current]')
      ?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [current]);
  return (
    <nav ref={nav} className={styles.menu} aria-label={label}>
      {anchors.map((anchor) => (
        <button
          key={anchor.title}
          type="button"
          className={styles.anchor}
          aria-current={current === anchor.title ? 'location' : undefined}
          onClick={() => {
            onGo?.(anchor.title);
            clicked.current = true;
            setInView(anchor.title);
            // After the unfolded section has rendered.
            requestAnimationFrame(() => {
              const heading = anchor.heading();
              heading?.scrollIntoView({ block: 'start' });
              const button = heading?.querySelector('button');
              if (button == null) heading?.setAttribute('tabindex', '-1');
              (button ?? heading)?.focus({ preventScroll: true });
            });
          }}
        >
          {anchor.title}
        </button>
      ))}
    </nav>
  );
}
