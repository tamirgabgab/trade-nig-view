import { ChevronsLeft, ChevronsRight, Ellipsis } from 'lucide-react';
import { useRef, useState, type MouseEvent } from 'react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { NO_SPLIT_QUERY, useMediaQuery } from './useMediaQuery.ts';
import { ActionMenu, type MenuItem } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import { RAIL_ENTRIES, RAIL_GROUPS, railOrder, type RailEntry } from './railItems.ts';
import styles from './RightSidebar.module.css';
import { useMenuButton } from './useMenuButton.ts';
import { usePresence } from './usePresence.ts';
import { useRovingToolbar } from './useRovingToolbar.ts';

interface RailProps {
  /** The side panel is open (its tab's button is pressed). */
  open: boolean;
  narrow: boolean;
}

/**
 * The right rail (G1, UT2, ADR 0182): the pinned buttons by group, scrolling inside its cell; at
 * its foot More tabs (the others) and the names' toggle, which never scroll away. A right-click
 * chooses the pinned buttons (as Settings › General › Side panel tabs does).
 */
export function Rail({ open, narrow }: RailProps) {
  const tab = useUiStore((s) => s.sidebarTab);
  // The lower tab of a split panel (UT3) counts as open too.
  const below = useUiStore((s) => s.sidebarBelow);
  const split = !useMediaQuery(NO_SPLIT_QUERY);
  const general = useSettingsStore((s) => s.general);
  const setAll = useSettingsStore((s) => s.set);
  const { rail } = general;
  const setRail = (patch: Partial<typeof rail>) => {
    setAll({ general: { ...general, rail: { ...rail, ...patch } } });
  };
  // Below 1024 px the chart keeps its width: icons only.
  const names = rail.names && !narrow;
  // One Tab stop; ↑/↓ move along the rail (UX9).
  const railRef = useRef<HTMLDivElement>(null);
  useRovingToolbar(railRef);
  const {
    open: moreOpen,
    setOpen: setMoreOpen,
    menu: moreMenu,
    wrapperRef: moreRef,
    menuId: moreId,
    close: closeMore,
  } = useMenuButton();
  const [pinning, setPinning] = useState(false);
  const pinMenu = usePresence(pinning ? true : null);

  const shownTab = (e: RailEntry) => open && (tab === e.id || (split && below === e.id));
  /** `toBelow` (Shift+click): under the open tab (UT3). */
  const activate = (e: RailEntry, toBelow = false) => {
    const ui = useUiStore.getState();
    if (e.id === 'learn') ui.openModal('learnIndex');
    else if (e.group === 'Pages')
      ui.setView(e.id as 'calendar' | 'screener' | 'board' | 'portfolio' | 'today' | 'wall');
    else ui.showSidebar(e.id as typeof tab, narrow, toBelow);
  };
  const label = (e: RailEntry) =>
    e.id === 'learn'
      ? 'Learn pages'
      : e.group === 'Pages'
        ? `Open ${e.title.toLowerCase()}`
        : `${shownTab(e) ? 'Hide' : 'Show'} ${e.title.toLowerCase()}`;

  const pinned = railOrder(rail.pinned);
  const others = RAIL_ENTRIES.filter((e) => !rail.pinned.includes(e.id));
  const moreItems: MenuItem[] = others.map((e, i) => ({
    label: e.title,
    group: e.group,
    divider: i > 0 && others[i - 1]?.group !== e.group,
    icon: <e.icon size={16} aria-hidden="true" />,
    ...(e.group === 'Pages' || e.id === 'learn' ? {} : { checked: shownTab(e) }),
    onSelect: () => {
      activate(e);
    },
  }));
  const pinItems: MenuItem[] = RAIL_ENTRIES.map((e) => ({
    label: e.title,
    group: e.group,
    checked: rail.pinned.includes(e.id),
    keepOpen: true,
    onSelect: () => {
      setRail({
        pinned: rail.pinned.includes(e.id)
          ? rail.pinned.filter((p) => p !== e.id)
          : [...rail.pinned, e.id],
      });
    },
  }));
  const openPinMenu = (event: MouseEvent) => {
    event.preventDefault();
    closeMore(false);
    setPinning(true);
  };

  return (
    <div
      ref={railRef}
      id="sidebar-rail"
      className={styles.widgetBar}
      data-names={names ? '' : undefined}
      role="toolbar"
      aria-label="Sidebar widgets"
      aria-orientation="vertical"
      onContextMenu={openPinMenu}
    >
      <div className={styles.railScroll}>
        {RAIL_GROUPS.map((group) => {
          const entries = pinned.filter((e) => e.group === group);
          if (entries.length === 0) return null;
          return (
            <div key={group} className={styles.railGroup} role="group" aria-label={group}>
              {names && (
                <span className={styles.railHeading} aria-hidden="true">
                  {group}
                </span>
              )}
              {entries.map((e) => (
                <IconButton
                  key={e.id}
                  label={label(e)}
                  tooltip={e.tooltip ?? (e.group === 'Pages' ? label(e) : `${group} · ${label(e)}`)}
                  icon={<e.icon size={20} />}
                  text={names ? e.title : undefined}
                  pressed={e.group === 'Pages' || e.id === 'learn' ? undefined : shownTab(e)}
                  tooltipSide="left"
                  aria-haspopup={e.id === 'learn' ? 'dialog' : undefined}
                  onClick={(event) => {
                    activate(e, event.shiftKey);
                  }}
                />
              ))}
            </div>
          );
        })}
      </div>
      <div className={styles.railFoot}>
        {others.length > 0 && (
          <div ref={moreRef} className={menuStyles.wrapper}>
            <IconButton
              label="More tabs"
              tooltip={`More tabs: ${others.map((e) => e.title).join(', ')}`}
              icon={<Ellipsis size={20} />}
              text={names ? 'More tabs' : undefined}
              tooltipSide="left"
              // The open tab is one of these: the button says so, as a pinned one would.
              data-active={others.some(shownTab) ? '' : undefined}
              aria-haspopup="menu"
              aria-expanded={moreOpen}
              aria-controls={moreOpen ? moreId : undefined}
              onClick={() => {
                setMoreOpen(!moreOpen);
              }}
            />
            {moreMenu.shown && (
              <ActionMenu
                key={moreMenu.key}
                id={moreId}
                label="More tabs"
                attrs={moreMenu.attrs}
                anchor={moreRef}
                style={{ left: 'auto', right: 'calc(100% + 4px)', top: 'auto', bottom: 0 }}
                onClose={closeMore}
                items={moreItems}
              />
            )}
          </div>
        )}
        {!narrow && (
          <IconButton
            label={names ? 'Hide names' : 'Show names'}
            icon={names ? <ChevronsRight size={20} /> : <ChevronsLeft size={20} />}
            text={names ? 'Hide names' : undefined}
            tooltipSide="left"
            aria-expanded={names}
            aria-controls="sidebar-rail"
            onClick={() => {
              setRail({ names: !rail.names });
            }}
          />
        )}
      </div>
      {pinMenu.shown && (
        <ActionMenu
          key={pinMenu.key}
          label="Rail buttons"
          attrs={pinMenu.attrs}
          // Beside the rail, from its top; a short window scrolls the list.
          style={{
            left: 'auto',
            right: 'calc(100% + 4px)',
            top: 0,
            maxHeight: '100%',
            overflowY: 'auto',
          }}
          onClose={(restore) => {
            setPinning(false);
            if (restore) railRef.current?.querySelector<HTMLButtonElement>('button')?.focus();
          }}
          items={pinItems}
        />
      )}
    </div>
  );
}
