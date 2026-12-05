import { Columns2, Grid2x2, RectangleHorizontal, Rows2, type LucideIcon } from 'lucide-react';

import type { Grid, SyncKey } from '../store/workspaceStore.ts';

/** How each chart grid is named and drawn (the grid menu and the palette, G9). */
export const GRID_CHOICES: Record<Grid, { label: string; icon: LucideIcon }> = {
  // A wide frame: a bare square read as a checkbox (UX10).
  '1x1': { label: 'One chart', icon: RectangleHorizontal },
  '1x2': { label: 'Two charts side by side', icon: Columns2 },
  '2x1': { label: 'Two charts stacked', icon: Rows2 },
  '2x2': { label: 'Four charts', icon: Grid2x2 },
};

/** What each sync shares ("Sync symbol"). */
export const SYNC_LABELS: Record<SyncKey, string> = {
  symbol: 'symbol',
  interval: 'interval',
  crosshair: 'crosshair',
  time: 'time range',
};
