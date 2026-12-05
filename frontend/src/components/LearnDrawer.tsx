import { X } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';

import { useIndicatorList } from '../api/indicators.ts';
import { useLearnIndex } from '../api/lab.ts';
import { PAGE_PREFIX, useUiStore } from '../store/uiStore.ts';
import { FilterView } from './FilterView.tsx';
import { IconButton } from './IconButton.tsx';
import styles from './LearnDrawer.module.css';
import { withDefaults } from './lab/labModel.ts';
import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import { TryIt } from './lab/TryIt.tsx';
import { LearnPage } from './LearnPage.tsx';
import { tabPanel } from './tabPanel.ts';
import { Tabs } from './Tabs.tsx';
import { ResizeHandle } from './ResizeHandle.tsx';
import { restoreFocus, type OverlayAttrs } from './usePresence.ts';
import type { IndicatorView } from './useChartIndicators.ts';

type Tab = 'page' | 'try' | 'filter';
const TABS: { id: Tab; label: string }[] = [
  { id: 'page', label: 'Page' },
  { id: 'try', label: 'Try it' },
  { id: 'filter', label: 'Filter view' },
];

/**
 * Right-hand drawer (over the watchlist, the chart stays visible) with the learn page of the
 * indicator whose book icon was pressed and, for averages, its measured filter response.
 */
export function LearnDrawer({
  views,
  learnFor,
  attrs,
}: {
  views: readonly IndicatorView[];
  /** Instance shown (ChartArea keeps it during the exit animation, see usePresence). */
  learnFor: string;
  attrs: OverlayAttrs;
}) {
  const openLearn = useUiStore((s) => s.openLearn);
  // The drawer lives in the chart area, which the planner covers: there it is raised above it.
  const overPlanner = useUiStore((s) => s.view !== 'chart');
  const learnNav = useUiStore((s) => s.learnNav);
  const [tab, setTab] = useState<Tab>('page');
  const titleId = useId();
  const width = usePanelWidthStore((s) => s.learn);
  const drawerRef = useRef<HTMLElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  // An indicator on the chart (its uid), or a page opened from the index ("page:<slug>").
  const view = views.find((v) => v.instance.uid === learnFor);
  // "page:<slug>#<heading>" (a learn link) opens the page at that heading.
  const [pageSlug = null, anchor = null] = learnFor.startsWith(PAGE_PREFIX)
    ? learnFor.slice(PAGE_PREFIX.length).split('#')
    : [];
  const registry = useIndicatorList().data;
  const index = useLearnIndex().data;
  const spec =
    view?.spec ??
    (pageSlug === null
      ? undefined
      : registry?.find((s) => s.id === index?.find((e) => e.slug === pageSlug)?.indicatorId));
  const slug = spec?.learnSlug ?? pageSlug;
  const title = spec?.name ?? index?.find((e) => e.slug === pageSlug)?.title ?? pageSlug ?? '';
  const params = view?.params ?? (spec === undefined ? {} : withDefaults(spec, {}));

  // Focus the selected tab on open and on a switch to another indicator; give focus back to
  // the Learn button that opened the drawer when it closes.
  useEffect(() => {
    const active = document.activeElement;
    if (active instanceof HTMLElement && !drawerRef.current?.contains(active)) {
      opener.current = active;
    }
    drawerRef.current?.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]')?.focus();
  }, [learnFor]);
  useEffect(() => {
    const drawer = drawerRef.current;
    return () => {
      restoreFocus(opener.current, drawer);
    };
  }, []);

  if (slug === null) return null;
  const tabs = TABS.filter(
    (t) =>
      t.id === 'page' ||
      (spec !== undefined && (t.id === 'try' || spec.category === 'moving_averages')),
  );
  const shown = tabs.some((t) => t.id === tab) ? tab : 'page';

  return (
    <aside
      ref={drawerRef}
      className={overPlanner ? `${styles.drawer ?? ''} ${styles.raised ?? ''}` : styles.drawer}
      // The App's column on a wide chart (it sets --learn-column), else over what is there.
      style={{ width: `var(--learn-column, min(${String(width)}px, 100vw))` }}
      {...attrs}
      aria-labelledby={titleId}
      // Documentation: a worked example keeps its precision (the 2-digit rule's exception, UX13).
      data-digits
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          event.preventDefault();
          openLearn(null);
        }
      }}
    >
      <ResizeHandle panel="learn" label="Resize the learn panel" />
      <header className={styles.header}>
        <div className={styles.heading}>
          <h2 id={titleId} className={styles.title}>
            {title}
          </h2>
          <span className={styles.subtitle}>
            {view?.label ??
              (spec !== undefined
                ? 'Learn page'
                : index?.find((e) => e.slug === pageSlug)?.kind === 'guide'
                  ? 'Guide'
                  : 'Concept')}
          </span>
        </div>
        <IconButton
          className={styles.close}
          label="Close learn panel"
          shortcut="Esc"
          icon={<X size={18} />}
          tooltipSide="bottom-end"
          onClick={() => {
            openLearn(null);
          }}
        />
      </header>
      <Tabs
        id={titleId}
        label="Learn sections"
        tabs={tabs.map((t) => [t.id, t.label] as const)}
        value={shown}
        onChange={setTab}
        className={styles.tabs}
        tabClassName={styles.tab}
      />
      <div className={styles.body} {...tabPanel(titleId, shown)}>
        {shown === 'page' || spec === undefined ? (
          <LearnPage slug={slug} anchor={anchor} nav={learnNav} />
        ) : shown === 'try' ? (
          <TryIt key={learnFor} spec={spec} initial={params} />
        ) : (
          <FilterView key={learnFor} spec={spec} params={params} />
        )}
      </div>
    </aside>
  );
}
