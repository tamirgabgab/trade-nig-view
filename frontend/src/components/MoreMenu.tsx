import { Ellipsis } from 'lucide-react';

import { MAX_PERIODS } from '../chart/barsByTime.ts';
import { MAX_COMPARE, useChartStore } from '../store/chartStore.ts';
import { toggleDemo } from '../store/demoStore.ts';
import { useHistoryStore } from '../store/historyStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { toggleAmounts, useSettingsStore } from '../store/settingsStore.ts';
import { isLightTheme, useThemeStore } from '../store/themeStore.ts';
import { useShownTheme } from './useShownTheme.ts';
import { useSnapshotStore } from '../store/snapshotStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { ActionMenu, type MenuItem } from './ActionMenu.tsx';
import styles from './ActionMenu.module.css';
import { IconButton } from './IconButton.tsx';
import { BAR_QUERIES, LAYOUT_STATUS, layoutItems, snapshotItems } from './toolbarItems.ts';
import { toggleFullscreen, useFullscreen } from './useFullscreen.ts';
import { useMediaQuery } from './useMediaQuery.ts';
import { useMenuButton } from './useMenuButton.ts';

/** Each group's first item draws the divider above it (none above the first group). */
function joinGroups(groups: MenuItem[][]): MenuItem[] {
  return groups
    .filter((group) => group.length > 0)
    .flatMap((group, i) => group.map((item, j) => (j === 0 ? { ...item, divider: i > 0 } : item)));
}

/**
 * The chart's "More" button (UX11): what the window's width took out of the top bar, in one menu
 * at the bar's right end; shown only while something is out.
 */
export function MoreMenu() {
  const spacious = useMediaQuery(BAR_QUERIES.spacious);
  const wide = useMediaQuery(BAR_QUERIES.wide);
  const cramped = useMediaQuery(BAR_QUERIES.cramped);
  const canUndo = useHistoryStore((s) => s.past.length > 0);
  const canRedo = useHistoryStore((s) => s.future.length > 0);
  const withBackdrop = useSnapshotStore((s) => s.withBackdrop);
  const theme = useShownTheme();
  const fullscreen = useFullscreen();
  const amountsHidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const status = useLayoutStore((s) => s.status);
  const compareFull = useChartStore(
    (s) => s.compare.length >= MAX_COMPARE && s.periods.length >= MAX_PERIODS,
  );
  const replaying = useReplayStore((s) => s.mode !== 'off');
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  if (!spacious) return null;

  const { openModal } = useUiStore.getState();
  const { undo, redo } = useHistoryStore.getState();
  const items = joinGroups([
    cramped
      ? [
          {
            label: 'Compare with another symbol',
            disabled: compareFull,
            onSelect: () => {
              openModal('compare');
            },
          },
          {
            label: replaying ? 'Exit bar replay' : 'Bar replay',
            onSelect: () => {
              const replay = useReplayStore.getState();
              if (replaying) replay.exit();
              else replay.start(useChartStore.getState().symbol);
            },
          },
        ]
      : [],
    wide
      ? [
          {
            label: 'Create alert',
            shortcut: 'Alt+A',
            onSelect: () => {
              openModal('alert');
            },
          },
        ]
      : [],
    [
      { label: 'Undo', shortcut: 'Ctrl+Z', disabled: !canUndo, onSelect: undo },
      { label: 'Redo', shortcut: 'Ctrl+Y', disabled: !canRedo, onSelect: redo },
    ],
    [
      // On, it stays in the bar (QW5).
      ...(amountsHidden
        ? []
        : [{ label: 'Hide amounts', shortcut: 'Alt+Shift+M', onSelect: toggleAmounts }]),
      {
        label: isLightTheme(theme) ? 'Switch to dark theme' : 'Switch to light theme',
        onSelect: useThemeStore.getState().toggleTheme,
      },
      {
        label: 'Show keyboard shortcuts',
        shortcut: '?',
        onSelect: () => {
          openModal('shortcuts');
        },
      },
      { label: 'Demo steps', onSelect: toggleDemo },
      ...(wide
        ? [
            {
              label: fullscreen ? 'Exit fullscreen' : 'Enter fullscreen',
              onSelect: toggleFullscreen,
            },
          ]
        : []),
    ],
    snapshotItems(withBackdrop),
    cramped ? layoutItems(LAYOUT_STATUS[status] ?? status) : [],
  ]);

  return (
    <div ref={wrapperRef} className={styles.wrapper}>
      <IconButton
        label="More"
        tooltip="More actions"
        icon={<Ellipsis size={18} />}
        tooltipSide="bottom-end"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        pressed={open}
        onClick={() => {
          setOpen(!open);
        }}
      />
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          id={menuId}
          label="More"
          attrs={menu.attrs}
          anchor={wrapperRef}
          // At the bar's right end: it opens to the left.
          style={{ left: 'auto', right: 0 }}
          onClose={close}
          items={items}
        />
      )}
    </div>
  );
}
