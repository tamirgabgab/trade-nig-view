import { ChevronDown, Link2, Link2Off } from 'lucide-react';

import { setFollowing, useFollowStore } from '../store/followStore.ts';
import { useMainWindow } from '../store/windowLink.ts';
import { ActionMenu } from './ActionMenu.tsx';
import menuStyles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import chip from './PageChip.module.css';
import { symbolName } from './symbolName.ts';
import { useMenuButton } from './useMenuButton.ts';

/** In the top bar of the window that follows (DH7): whether it does, with a click to stop and to
 *  follow again, and a menu of what else it takes from the main window. */
export function FollowControl() {
  const { on, interval, crosshair, waiting } = useFollowStore();
  const main = useMainWindow((s) => s.main);
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const [text, why] = !on
    ? ['Not following', 'Follow the main window’s symbol again']
    : main === null
      ? ['No main window', 'It follows again when ChartLab is opened']
      : waiting !== null
        ? [
            `${symbolName(waiting)} waits`,
            'The main window’s symbol comes when the replay, the drawing or the dialog here ends',
          ]
        : ['Following', 'It shows the main window’s symbol: click to stop'];
  return (
    <div ref={wrapperRef} className={menuStyles.wrapper} style={{ display: 'flex' }}>
      <button
        type="button"
        className={chip.chip}
        aria-label={`Follow the main window: ${text}`}
        aria-pressed={on}
        title={why}
        onClick={() => {
          setFollowing(!on);
        }}
      >
        {on ? <Link2 size={16} aria-hidden="true" /> : <Link2Off size={16} aria-hidden="true" />}
        {text}
      </button>
      <IconButton
        label="What follows"
        icon={<ChevronDown size={14} />}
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
          label="What follows"
          attrs={menu.attrs}
          anchor={wrapperRef}
          onClose={close}
          items={[
            {
              label: 'Its interval too',
              checked: interval,
              keepOpen: true,
              onSelect: () => {
                useFollowStore.setState({ interval: !interval });
              },
            },
            {
              label: 'Its crosshair too',
              checked: crosshair,
              keepOpen: true,
              onSelect: () => {
                useFollowStore.setState({ crosshair: !crosshair });
              },
            },
          ]}
        />
      )}
    </div>
  );
}
