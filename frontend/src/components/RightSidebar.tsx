import { Maximize2, Minimize2, X } from 'lucide-react';
import { useEffect, useRef, type KeyboardEvent as ReactKeyboardEvent } from 'react';

import { usePanelWidthStore, useSidePanelWidth, useTabWidth } from '../store/panelWidthStore.ts';
import { useUiStore, type SidebarTab } from '../store/uiStore.ts';
import { GuideButton } from './GuideButton.tsx';
import { IconButton } from './IconButton.tsx';
import { OpenBelowMenu } from './OpenBelowMenu.tsx';
import { PanelBody } from './PanelBody.tsx';
import { Rail } from './Rail.tsx';
import { RAIL_ENTRIES } from './railItems.ts';
import { ResizeHandle } from './ResizeHandle.tsx';
import styles from './RightSidebar.module.css';
import { SymbolCard } from './SymbolCard.tsx';
import { NARROW_QUERY, NO_SPLIT_QUERY, useMediaQuery } from './useMediaQuery.ts';
import { usePresence } from './usePresence.ts';

interface RightSidebarProps {
  className?: string | undefined;
}

/**
 * The side panel (one tab of the rail's) plus the rail on the far right. On a wide window the
 * panel is a column (its button collapses it, 280 px at most under 1100 px); below 1024 px it
 * floats over the chart, opened from a button and closed with that button, Esc or a click outside.
 * From 1100 px (UT3, ADR 0184) each tab keeps its own width (Widen: half the window), and a second
 * tab can open below the first, with a line between them.
 */
export function RightSidebar({ className }: RightSidebarProps) {
  const narrow = useMediaQuery(NARROW_QUERY);
  const { docked, floating } = useUiStore((s) => s.watchlist);
  const tab = useUiStore((s) => s.sidebarTab);
  const closeFloating = useUiStore((s) => s.closeFloatingWatchlist);
  const open = narrow ? floating : docked;
  const panel = usePresence(open ? tab : null);
  const shownTab = RAIL_ENTRIES.find((t) => t.id === panel.shown);
  const asideRef = useRef<HTMLElement>(null);
  const panelWidth = useSidePanelWidth();
  const split = !useMediaQuery(NO_SPLIT_QUERY);
  const below = useUiStore((s) => s.sidebarBelow);
  const lower = usePresence(open && split ? below : null);
  const lowerTab = RAIL_ENTRIES.find((t) => t.id === lower.shown);
  const setBelow = useUiStore((s) => s.setSidebarBelow);
  const belowHeight = usePanelWidthStore((s) => s.below);
  const wide = useTabWidth(tab) === 'wide';
  const setTabWidth = usePanelWidthStore((s) => s.setTabWidth);
  const openBelowRef = useRef<HTMLDivElement>(null);
  // Esc on the lower tab's header or line closes it, the focus back on Open below; in its
  // content the key stays the content's (a rename, a pick on the chart).
  const onLowerKey = (event: ReactKeyboardEvent) => {
    if (event.key !== 'Escape' || event.defaultPrevented) return;
    if (event.target instanceof Element && event.target.closest(`.${styles.scroll}`) !== null)
      return;
    event.preventDefault();
    setBelow(null);
    openBelowRef.current?.querySelector('button')?.focus();
  };

  // Keyed by its tab: the content slides in on opening and on each change of tab (UT2).
  // The watchlist's symbol card only on top: in the shorter lower part it would hide the rows.
  const body = (t: SidebarTab, card: boolean) => (
    <>
      <div key={t} className={card ? `${styles.scroll} ${styles.hug}` : styles.scroll}>
        <PanelBody tab={t} />
      </div>
      {card && <SymbolCard />}
    </>
  );

  // Floating: Esc or a click outside the sidebar closes it.
  useEffect(() => {
    if (!narrow || !floating) return;
    const onKeyDown = (event: KeyboardEvent) => {
      // An Esc that closed a dialog or panel first (they preventDefault) is not for us.
      if (event.key === 'Escape' && !event.defaultPrevented) closeFloating();
    };
    const onPointerDown = (event: PointerEvent) => {
      if (!(event.target instanceof Node) || !asideRef.current?.contains(event.target)) {
        closeFloating();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('pointerdown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('pointerdown', onPointerDown);
    };
  }, [narrow, floating, closeFloating]);

  return (
    <aside
      ref={asideRef}
      className={[styles.sidebar, className].join(' ')}
      aria-label="Watchlist and details"
    >
      {panel.shown !== null && (
        <section
          id="side-panel"
          className={[styles.panel, narrow ? styles.floating : ''].join(' ')}
          // A width dragged on a larger screen still leaves the chart 360 px on a smaller one.
          style={{
            width: `min(${String(panelWidth)}px, max(260px, calc(100vw - var(--size-widgetbar) - 360px)))`,
          }}
          // From 600 px its tabs lay out in two columns (PanelColumns.module.css, UT3).
          data-wide={split && panelWidth >= 600 ? '' : undefined}
          {...panel.attrs}
        >
          <ResizeHandle
            panel="sidebar"
            label="Resize the side panel"
            shown={panelWidth}
            set={
              split
                ? (width) => {
                    setTabWidth(tab, width);
                  }
                : undefined
            }
          />
          {/* The top tab and the lower one are sibling regions, each named by its title (UT3). */}
          <section className={styles.top} aria-labelledby="sidebar-title">
            <div className={styles.panelHeader}>
              <span id="sidebar-title">{shownTab?.title}</span>
              <span className={styles.headerTools}>
                {shownTab?.guide !== undefined && <GuideButton section={shownTab.guide} />}
                {split && (
                  <>
                    <OpenBelowMenu top={tab} buttonRef={openBelowRef} />
                    <IconButton
                      label={wide ? 'Narrow the panel' : 'Widen the panel'}
                      tooltip={
                        wide
                          ? `Narrow ${shownTab?.title ?? 'the panel'}`
                          : 'Widen to half the window'
                      }
                      icon={wide ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
                      tooltipSide="bottom-end"
                      pressed={wide}
                      onClick={() => {
                        setTabWidth(tab, wide ? usePanelWidthStore.getState().sidebar : 'wide');
                      }}
                    />
                  </>
                )}
              </span>
            </div>
            {body(panel.shown, panel.shown === 'watchlist')}
          </section>
          {lower.shown !== null && (
            <section
              className={styles.lower}
              // The top tab keeps 160 px however high the lower one was dragged.
              style={{ height: `min(${String(belowHeight)}px, calc(100% - 160px))` }}
              aria-labelledby="sidebar-below-title"
              onKeyDown={onLowerKey}
              {...lower.attrs}
            >
              <ResizeHandle panel="below" edge="top" label="Resize the lower tab" />
              <div className={styles.panelHeader}>
                <span id="sidebar-below-title">{lowerTab?.title}</span>
                <span className={styles.headerTools}>
                  {lowerTab?.guide !== undefined && <GuideButton section={lowerTab.guide} />}
                  <IconButton
                    label={`Close ${lowerTab?.title ?? 'the lower tab'}`}
                    icon={<X size={16} />}
                    tooltipSide="bottom-end"
                    onClick={() => {
                      setBelow(null);
                    }}
                  />
                </span>
              </div>
              {body(lower.shown, false)}
            </section>
          )}
        </section>
      )}
      <Rail open={open} narrow={narrow} />
    </aside>
  );
}
