import { ChevronRight } from 'lucide-react';
import { useEffect, type KeyboardEventHandler, type ReactNode } from 'react';

import {
  SECTION_TITLES,
  sectionHeadingId,
  useStrategyStore,
  type SectionId,
} from '../store/strategyStore.ts';
import styles from './Sections.module.css';

/**
 * One section of the Strategy tab (UX8): a region named by its heading, whose button folds it.
 * A folded section stays mounted (hidden), so its fields keep what was typed.
 */
export function StrategySection({
  id,
  actions,
  onKeyDown,
  children,
}: {
  id: SectionId;
  /** Beside the heading: the leaderboard's "?". */
  actions?: ReactNode;
  onKeyDown?: KeyboardEventHandler<HTMLElement> | undefined;
  children: ReactNode;
}) {
  const open = useStrategyStore((s) => s.open[id]);
  const asked = useStrategyStore((s) => s.go === id);
  useEffect(() => {
    if (!asked) return;
    document.getElementById(sectionHeadingId(id))?.scrollIntoView({ block: 'start' });
    useStrategyStore.getState().goTo(null);
  }, [asked, id]);
  const body = `${sectionHeadingId(id)}-body`;
  return (
    <section
      className={styles.section}
      aria-labelledby={sectionHeadingId(id)}
      onKeyDown={onKeyDown}
    >
      <div className={styles.head}>
        <h2 id={sectionHeadingId(id)} className={styles.heading}>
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
            {SECTION_TITLES[id]}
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
