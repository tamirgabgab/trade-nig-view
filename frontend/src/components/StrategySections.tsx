import { ChevronRight } from 'lucide-react';
import { useEffect, useRef, useState, type ReactNode } from 'react';

import { SECTIONS, useStrategyStore, type SectionId } from '../store/strategyStore.ts';
import styles from './StrategySections.module.css';

const TITLES: Record<SectionId, string> = {
  build: 'Build',
  backtest: 'Backtest',
  evaluate: 'Evaluate',
  leaderboard: 'Leaderboard',
  ideas: 'Ideas',
};

const headingId = (id: SectionId) => `strategy-section-${id}`;

/**
 * The Strategy tab's anchor menu (UX8): sticky at the top of the panel. An anchor unfolds its
 * section, scrolls to it and focuses its heading; the section in view is the current one.
 */
export function SectionMenu() {
  const nav = useRef<HTMLElement>(null);
  const [current, setCurrent] = useState<SectionId>('build');
  useEffect(() => {
    // The panel scrolls, not the window: scroll events do not bubble, so listen while capturing.
    const onScroll = () => {
      const bottom = nav.current?.getBoundingClientRect().bottom ?? 0;
      let inView: SectionId = 'build';
      for (const id of SECTIONS) {
        const top = document.getElementById(headingId(id))?.getBoundingClientRect().top;
        if (top !== undefined && top <= bottom + 8) inView = id;
      }
      setCurrent(inView);
    };
    document.addEventListener('scroll', onScroll, true);
    return () => {
      document.removeEventListener('scroll', onScroll, true);
    };
  }, []);
  const go = (id: SectionId) => {
    useStrategyStore.getState().setOpen(id, true);
    setCurrent(id);
    // After the unfolded section has rendered.
    requestAnimationFrame(() => {
      const heading = document.getElementById(headingId(id));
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
          {TITLES[id]}
        </button>
      ))}
    </nav>
  );
}

/**
 * One section of the Strategy tab (UX8): a region named by its heading, whose button folds it.
 * A folded section stays mounted (hidden), so its fields keep what was typed.
 */
export function StrategySection({
  id,
  actions,
  children,
}: {
  id: SectionId;
  /** Beside the heading: the leaderboard's "?". */
  actions?: ReactNode;
  children: ReactNode;
}) {
  const open = useStrategyStore((s) => s.open[id]);
  const body = `${headingId(id)}-body`;
  return (
    <section className={styles.section} aria-labelledby={headingId(id)}>
      <div className={styles.head}>
        <h2 id={headingId(id)} className={styles.heading}>
          <button
            type="button"
            className={styles.toggle}
            aria-expanded={open}
            aria-controls={body}
            onClick={() => {
              useStrategyStore.getState().setOpen(id, !open);
            }}
          >
            <ChevronRight size={14} className={styles.chevron} aria-hidden />
            {TITLES[id]}
          </button>
        </h2>
        {actions}
      </div>
      <div id={body} hidden={!open}>
        {children}
      </div>
    </section>
  );
}
