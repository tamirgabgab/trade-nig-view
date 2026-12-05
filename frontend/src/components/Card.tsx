import { useId, type ReactNode } from 'react';

import styles from './Card.module.css';

/**
 * A titled block of a form or a page (UX7, the design direction's Card): a plain border and a
 * heading, in place of a fieldset's notched legend. A group named by its title, as a fieldset is.
 */
export function Card({
  title,
  actions,
  className,
  children,
}: {
  title: ReactNode;
  /** Beside the title (a track's Remove). */
  actions?: ReactNode;
  className?: string | undefined;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <div role="group" aria-labelledby={id} className={[styles.card, className].join(' ')}>
      <div className={styles.head}>
        <h2 id={id} className={styles.title}>
          {title}
        </h2>
        {actions}
      </div>
      {children}
    </div>
  );
}
