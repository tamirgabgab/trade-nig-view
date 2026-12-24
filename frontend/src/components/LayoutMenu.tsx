import { ChevronDown } from 'lucide-react';

import { useLayoutStore } from '../store/layoutStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import styles from './LayoutMenu.module.css';
import { LAYOUT_STATUS, layoutItems } from './toolbarItems.ts';
import { useMenuButton } from './useMenuButton.ts';

/** Top-right layout menu: the open layout's name and save state; save, rename, copy, open. */
export function LayoutMenu() {
  const name = useLayoutStore((s) => s.name);
  const status = useLayoutStore((s) => s.status);
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();

  return (
    <div ref={wrapperRef} className={`${menuStyles.wrapper} ${styles.room}`}>
      <button
        type="button"
        className={styles.button}
        aria-label={`Layout: ${name}, ${LAYOUT_STATUS[status] ?? status}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      >
        {/* The shown "Unnamed Saved" is in the name, word for word (2.5.3): the space between
            the spans, and a comma, not brackets (label-in-name checks drop a bracketed part). */}
        <span className={styles.name} title={name}>
          {name}
        </span>{' '}
        <span className={styles.status} data-status={status}>
          {LAYOUT_STATUS[status]}
        </span>
        <ChevronDown size={14} aria-hidden="true" />
      </button>
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          id={menuId}
          label="Layout"
          attrs={menu.attrs}
          anchor={wrapperRef}
          style={{ right: 0, left: 'auto' }}
          onClose={close}
          items={layoutItems()}
        />
      )}
    </div>
  );
}
