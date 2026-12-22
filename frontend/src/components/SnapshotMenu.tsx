import { Camera } from 'lucide-react';

import { useSnapshotStore } from '../store/snapshotStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import styles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import { snapshotItems } from './toolbarItems.ts';
import { useMenuButton } from './useMenuButton.ts';

/** Camera button: a menu to copy the chart image (also Alt+S, in useAppHotkeys) or save a PNG,
 *  with the chart's background under it or not (ER5). */
export function SnapshotMenu() {
  const { open, setOpen, menu, wrapperRef, close } = useMenuButton();
  const withBackdrop = useSnapshotStore((s) => s.withBackdrop);

  return (
    <div ref={wrapperRef} className={styles.wrapper}>
      <IconButton
        label="Take a snapshot"
        icon={<Camera size={18} />}
        tooltipSide="left"
        aria-haspopup="menu"
        aria-expanded={open}
        pressed={open}
        onClick={() => {
          setOpen(!open);
        }}
      />
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          label="Snapshot"
          attrs={menu.attrs}
          anchor={wrapperRef}
          style={{ left: 'auto', right: 0 }}
          onClose={close}
          items={snapshotItems(withBackdrop)}
        />
      )}
    </div>
  );
}
