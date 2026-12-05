import { useReplayStore } from '../store/replayStore.ts';
import { GRIDS, setGrid, setSync, SYNC_KEYS, useWorkspaceStore } from '../store/workspaceStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import styles from './ActionMenu.module.css';
import { GRID_CHOICES, SYNC_LABELS } from './chartGrid.ts';
import { IconButton } from './IconButton.tsx';
import { useMenuButton } from './useMenuButton.ts';

const ICON_SIZE = 18;

/** Top-toolbar chart grid (G9): one, two or four charts, and what they share. */
export function ChartLayoutMenu() {
  const grid = useWorkspaceStore((s) => s.grid);
  const sync = useWorkspaceStore((s) => s.sync);
  const replaying = useReplayStore((s) => s.mode !== 'off');
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const Icon = GRID_CHOICES[grid].icon;

  return (
    <div ref={wrapperRef} className={styles.wrapper}>
      <IconButton
        label={`Chart grid: ${GRID_CHOICES[grid].label}`}
        icon={<Icon size={ICON_SIZE} />}
        // Near the bar's right end: a centred tooltip would stick out of the window (UX11).
        tooltipSide="bottom-end"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen(!open);
        }}
        onKeyDown={(event) => {
          if (!open && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
            event.preventDefault();
            setOpen(true);
          }
        }}
      />
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          id={menuId}
          label="Chart grid"
          attrs={menu.attrs}
          anchor={wrapperRef}
          // At the bar's right end: opens to the left, inside the window.
          style={{ right: 0, left: 'auto' }}
          initialActive={GRIDS.indexOf(grid)}
          onClose={close}
          items={[
            ...GRIDS.map((id) => {
              const ItemIcon = GRID_CHOICES[id].icon;
              return {
                label: GRID_CHOICES[id].label,
                radio: true,
                checked: id === grid,
                // A replay runs over the charts shown.
                ...(replaying && id !== grid ? { hint: 'after the replay' } : {}),
                icon: <ItemIcon size={16} aria-hidden="true" />,
                onSelect: () => {
                  setGrid(id);
                },
              };
            }),
            ...SYNC_KEYS.map((key, i) => ({
              label: `Sync ${SYNC_LABELS[key]}`,
              checked: sync[key],
              divider: i === 0,
              onSelect: () => {
                setSync(key, !sync[key]);
              },
            })),
          ]}
        />
      )}
    </div>
  );
}
