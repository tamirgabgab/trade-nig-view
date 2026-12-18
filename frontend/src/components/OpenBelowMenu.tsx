import { PanelBottom } from 'lucide-react';
import type { RefObject } from 'react';

import { useUiStore, type SidebarTab } from '../store/uiStore.ts';
import { ActionMenu, type MenuItem } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import { RAIL_ENTRIES } from './railItems.ts';
import { useMenuButton } from './useMenuButton.ts';

const TABS = RAIL_ENTRIES.filter((e) => e.id !== 'learn' && e.group !== 'Pages');

/** The side panel header's Open below (UT3): a menu of the tabs to show under `top`, the lower
 *  one ticked (picking it again takes it away). Shift+click on a rail button does the same. */
export function OpenBelowMenu({
  top,
  buttonRef,
}: {
  top: SidebarTab;
  /** Where the focus goes back when the lower tab closes from the keyboard. */
  buttonRef?: RefObject<HTMLDivElement | null>;
}) {
  const below = useUiStore((s) => s.sidebarBelow);
  const setBelow = useUiStore((s) => s.setSidebarBelow);
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const tabs = TABS.filter((e) => e.id !== top);
  const items: MenuItem[] = tabs.map((e, i) => ({
    label: e.title,
    group: e.group,
    divider: i > 0 && tabs[i - 1]?.group !== e.group,
    icon: <e.icon size={16} aria-hidden="true" />,
    checked: below === e.id,
    onSelect: () => {
      setBelow(below === e.id ? null : (e.id as SidebarTab));
    },
  }));

  return (
    <div
      ref={(node) => {
        wrapperRef.current = node;
        if (buttonRef !== undefined) buttonRef.current = node;
      }}
      className={menuStyles.wrapper}
    >
      <IconButton
        label="Open below"
        tooltip="Open a tab below this one (or Shift+click a rail button)"
        tooltipSide="bottom-end"
        icon={<PanelBottom size={16} />}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      />
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          id={menuId}
          label="Open below"
          attrs={menu.attrs}
          anchor={wrapperRef}
          style={{ left: 'auto', right: 0 }}
          onClose={close}
          items={items}
        />
      )}
    </div>
  );
}
