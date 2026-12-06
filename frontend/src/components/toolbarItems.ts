import { saveLayoutNow } from '../store/layoutSync.ts';
import { useUiStore } from '../store/uiStore.ts';
import type { MenuItem } from './ActionMenu.tsx';
import { defaultChartItems } from './defaultChartActions.ts';

/** The widths under which the chart's buttons leave the top bar (Toolbar.module.css) for the
 *  More menu (UX11). */
export const BAR_QUERIES = {
  /** Undo, Redo, the theme and the snapshot. */
  spacious: '(max-width: 1439px)',
  /** The keyboard shortcuts. */
  roomy: '(max-width: 1159px)',
  /** Alert and fullscreen. */
  wide: '(max-width: 1119px)',
  /** Compare, Replay and the layout's name. */
  cramped: '(max-width: 959px)',
} as const;

/** A layout's save state, as the bar and the More menu show it. */
export const LAYOUT_STATUS: Record<string, string> = {
  loading: 'Loading…',
  saving: 'Saving…',
  saved: 'Saved',
  error: 'Not saved',
};

/** The snapshot menu's actions (its camera button, and the top bar's More menu, UX11). */
export function snapshotItems(): MenuItem[] {
  const { requestSnapshot } = useUiStore.getState();
  return [
    {
      label: 'Copy image',
      shortcut: 'Alt+S',
      onSelect: () => {
        requestSnapshot('copy');
      },
    },
    {
      label: 'Download PNG',
      onSelect: () => {
        requestSnapshot('download');
      },
    },
  ];
}

/** The layout menu's actions (its button, and the top bar's More menu, UX11); `status` is shown
 *  beside Save layout where the layout's name and state are not in the bar. */
export function layoutItems(status?: string): MenuItem[] {
  const { openModal } = useUiStore.getState();
  return [
    {
      label: 'Save layout',
      shortcut: 'Ctrl+S',
      ...(status === undefined ? {} : { hint: status }),
      onSelect: saveLayoutNow,
    },
    {
      label: 'Rename…',
      onSelect: () => {
        openModal('layoutRename');
      },
    },
    {
      label: 'Make a copy…',
      onSelect: () => {
        openModal('layoutCopy');
      },
    },
    {
      label: 'Open layout…',
      divider: true,
      onSelect: () => {
        openModal('layouts');
      },
    },
    ...defaultChartItems(),
  ];
}
