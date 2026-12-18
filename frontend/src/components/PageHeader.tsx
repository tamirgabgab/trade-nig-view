import type { ReactNode } from 'react';

import { GuideButton } from './GuideButton.tsx';
import styles from './PageHeader.module.css';

/**
 * A view's header (UX5, ADR 0105): its title · its tabs · its actions · `?` (the guide section of
 * the open tab). Every view but the chart has one, in the same place and order.
 */
export function PageHeader({
  title,
  tabs,
  actions,
  guide,
}: {
  title: string;
  /** The view's tab strip (a `role="tablist"`), if it has tabs. */
  tabs?: ReactNode;
  actions?: ReactNode;
  /** `<chapter slug>#<heading anchor>` of the guide, e.g. `guide-planner#the-market-tab`. */
  guide?: string | undefined;
}) {
  return (
    <header className={styles.header}>
      {/* Where "Skip to content" goes (UX9). */}
      <h1 className={styles.title} data-page-title="">
        {title}
      </h1>
      <div className={styles.tabs}>{tabs}</div>
      {/* The `?` ends the actions, so it wraps with them on a narrow window (UT1). */}
      {actions !== undefined ? (
        <div className={styles.actions}>
          {actions}
          {guide !== undefined && <GuideButton section={guide} />}
        </div>
      ) : (
        guide !== undefined && <GuideButton section={guide} />
      )}
    </header>
  );
}
