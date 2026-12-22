import { ChevronDown } from 'lucide-react';

import { useUiStore, type View } from '../store/uiStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import styles from './PageChip.module.css';
import { RAIL_ENTRIES } from './railItems.ts';
import { useMenuButton } from './useMenuButton.ts';

/** The rail's five pages (Today, Calendar, Screener, Watch board, Portfolio). */
const PAGES = RAIL_ENTRIES.filter((e) => e.group === 'Pages');

/** After the view switch while a rail page is open (ER4): its icon and name, and a menu of the
 *  five pages. They stay out of the switch, which already fills the bar (ADR 0192, 0228). */
export function PageChip() {
  const view = useUiStore((s) => s.view);
  const page = PAGES.find((p) => p.id === view);
  // A chip of its own per page: a menu left open by a hotkey's or Back's move does not come back.
  return page ? <Chip key={page.id} page={page} /> : null;
}

function Chip({ page }: { page: (typeof PAGES)[number] }) {
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const Icon = page.icon;
  return (
    <div ref={wrapperRef} className={menuStyles.wrapper}>
      <button
        type="button"
        className={styles.chip}
        aria-label={`Page: ${page.title}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      >
        <Icon size={16} aria-hidden="true" />
        {page.title}
        <ChevronDown size={14} aria-hidden="true" />
      </button>
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          id={menuId}
          label="Pages"
          attrs={menu.attrs}
          anchor={wrapperRef}
          onClose={close}
          initialActive={PAGES.indexOf(page)}
          items={PAGES.map((p) => {
            const PageIcon = p.icon;
            return {
              label: p.title,
              icon: <PageIcon size={16} />,
              radio: true,
              checked: p === page,
              onSelect: () => {
                useUiStore.getState().setView(p.id as View);
              },
            };
          })}
        />
      )}
    </div>
  );
}
