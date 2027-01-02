import { ChevronDown } from 'lucide-react';
import { useEffect, type RefObject } from 'react';

import { useUiStore, type View } from '../store/uiStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import styles from './PageChip.module.css';
import { RAIL_PAGES, type RailEntry } from './railItems.ts';
import { useMenuButton } from './useMenuButton.ts';

/** The open page's chip and its menu of the rail's pages (ER4). `pickedRef` is set when the menu
 *  picks another page, whose chip then takes the focus over (ER7). On a page the switch beside it
 *  names already (DP1), it says what it opens: the other pages. */
export function PageChipButton({
  page,
  pickedRef,
}: {
  page: RailEntry;
  pickedRef: RefObject<boolean>;
}) {
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  useEffect(() => {
    if (!pickedRef.current) return;
    pickedRef.current = false;
    wrapperRef.current?.querySelector('button')?.focus();
  }, [pickedRef, wrapperRef]);
  const Icon = page.icon;
  const named = page.id !== 'today' && page.id !== 'portfolio';
  return (
    <div ref={wrapperRef} className={menuStyles.wrapper}>
      <button
        type="button"
        className={styles.chip}
        aria-label={named ? `Page: ${page.title}` : 'More pages'}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      >
        {named && <Icon size={16} aria-hidden="true" />}
        {named ? page.title : 'More pages'}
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
          initialActive={RAIL_PAGES.indexOf(page)}
          items={RAIL_PAGES.map((p) => {
            const PageIcon = p.icon;
            return {
              label: p.title,
              icon: <PageIcon size={16} />,
              radio: true,
              checked: p === page,
              onSelect: () => {
                pickedRef.current = p !== page;
                useUiStore.getState().setView(p.id as View);
              },
            };
          })}
        />
      )}
    </div>
  );
}
