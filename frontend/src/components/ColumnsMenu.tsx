import { Columns3 } from 'lucide-react';

import { ActionMenu } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import { useMenuButton } from './useMenuButton.ts';

/**
 * A table's columns (XY4, QW4): each shown or hidden (the menu stays open for several), and back
 * to the first ones; the caller keeps them.
 */
export function ColumnsMenu<C extends string>({
  label,
  columns,
  shown,
  onToggle,
  onReset,
}: {
  label: string;
  columns: readonly { id: C; name: string }[];
  shown: readonly C[];
  onToggle: (id: C) => void;
  onReset: () => void;
}) {
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  return (
    <div ref={wrapperRef} className={menuStyles.wrapper}>
      <IconButton
        label={label}
        icon={<Columns3 size={18} />}
        tooltipSide="bottom-end"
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
          label={label}
          attrs={menu.attrs}
          anchor={wrapperRef}
          onClose={close}
          style={{ right: 0, left: 'auto' }}
          items={[
            ...columns.map((c) => ({
              label: c.name,
              checked: shown.includes(c.id),
              keepOpen: true,
              onSelect: () => {
                onToggle(c.id);
              },
            })),
            { label: 'Reset columns', divider: true, onSelect: onReset },
          ]}
        />
      )}
    </div>
  );
}
