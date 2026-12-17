import { Columns3 } from 'lucide-react';

import { DEFAULT_VIEW, type WatchlistView } from '../api/watchlists.ts';
import { ActionMenu } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import { useMenuButton } from './useMenuButton.ts';
import { COLUMNS, toggled } from './watchlistColumns.ts';

/**
 * The watchlist's columns (XY4): the quotes' and the screener's fields, each shown or hidden
 * (the menu stays open for several), and back to the quotes' alone; kept with the list.
 */
export function WatchlistColumnsMenu({
  view,
  onChange,
}: {
  view: WatchlistView;
  onChange: (view: WatchlistView) => void;
}) {
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  return (
    <div ref={wrapperRef} className={menuStyles.wrapper}>
      <IconButton
        label="Watchlist columns"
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
          label="Watchlist columns"
          attrs={menu.attrs}
          anchor={wrapperRef}
          onClose={close}
          style={{ right: 0, left: 'auto' }}
          items={[
            ...COLUMNS.map((c) => ({
              label: c.name,
              checked: view.columns.includes(c.id),
              keepOpen: true,
              onSelect: () => {
                onChange(toggled(view, c.id));
              },
            })),
            {
              label: 'Reset columns',
              divider: true,
              onSelect: () => {
                onChange(DEFAULT_VIEW);
              },
            },
          ]}
        />
      )}
    </div>
  );
}
