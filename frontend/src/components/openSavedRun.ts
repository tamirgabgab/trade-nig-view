import type { QueryClient } from '@tanstack/react-query';

import { errorText } from '../api/client.ts';
import { fetchSavedRun, type SavedRunRow } from '../api/savedRuns.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { runTitle } from './runDiff.ts';

/** A saved run's results, under the chart. */
export function openSavedRun(client: QueryClient, row: SavedRunRow): void {
  const ui = useUiStore.getState();
  fetchSavedRun(client, row.id).then(
    (run) => {
      ui.setView('chart');
      ui.openSidebar('strategy');
      useStrategyStore.getState().showRun({ query: run.query, split: null, saved: row.id });
    },
    (e: unknown) => {
      ui.showError(`Could not open the run ${runTitle(row)}: ${errorText(e)}`);
    },
  );
}
