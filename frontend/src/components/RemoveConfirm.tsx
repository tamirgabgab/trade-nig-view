import { useQueryClient, type QueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { ALERTS_KEY, alertActions, drawingAlerts, useAlerts, type Alert } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import { flushDrawingSave } from './drawingRemoval.ts';
import { plural } from './formatNumber.ts';
import type { IndicatorView } from './useChartIndicators.ts';

/** The drawings' alerts and what to do with them (LP5): delete them, or keep them paused. */
interface Linked {
  client: QueryClient;
  alerts: Alert[];
  remove: boolean;
}

/** Remove the chosen objects at once; one toast can put them all back. */
function removeObjects(drawings: boolean, indicators: boolean, linked?: Linked): void {
  const ui = useUiStore.getState();
  const parts: string[] = [];
  const undo: (() => void)[] = [];
  if (drawings) {
    const { removeAll, restoreAll } = useDrawingStore.getState();
    const removed = removeAll();
    parts.push(plural(removed.drawings.length, 'drawing'));
    undo.push(() => {
      restoreAll(removed);
    });
  }
  if (linked !== undefined && linked.alerts.length > 0) {
    const { client, alerts } = linked;
    const failed = (e: unknown) => {
      ui.showToast(`The alerts could not be changed (${errorText(e)})`);
    };
    const refresh = () =>
      flushDrawingSave().then(() => client.invalidateQueries({ queryKey: ALERTS_KEY }));
    if (linked.remove) {
      const actions = alertActions(client);
      Promise.all(alerts.map((a) => actions.remove(a.id))).catch(failed);
      parts.push(plural(alerts.length, 'alert'));
      undo.push(() => {
        flushDrawingSave()
          .then(() => Promise.all(alerts.map((a) => actions.create(a.body))))
          .catch(failed);
      });
    } else {
      void refresh();
      undo.push(() => void refresh());
    }
  }
  if (indicators) {
    const { removeAll, restoreAll } = useIndicatorStore.getState();
    ui.forgetIndicator();
    const removed = removeAll();
    parts.push(plural(removed.length, 'indicator'));
    undo.push(() => {
      restoreAll(removed);
    });
  }
  ui.showToast(`Removed ${parts.join(' and ')}`, () => {
    for (const fn of undo) fn();
  });
}

/**
 * The confirmation of the bulk removals (the trash menu, the chart menu): it names what goes.
 * Rendered while one of the remove modals is open; asks nothing under Confirm: Never, unless the
 * drawings have alerts (LP5: delete them too, or keep them paused until the drawings are back).
 */
export function RemoveConfirm({ views }: { views: readonly IndicatorView[] }) {
  const modal = useUiStore((s) => s.modal);
  const closeModal = useUiStore((s) => s.closeModal);
  const client = useQueryClient();
  const read = useAlerts(); // the list the drawings' alerts are read from
  const symbol = useDrawingStore((s) => s.symbol);
  const ids = useDrawingStore((s) => s.drawings).map((d) => d.id);
  // Settings › General › Confirm: Never (DEF3) removes at once; Undo stays in the toast.
  const never = useSettingsStore((s) => s.general.confirm === 'never');
  const removing =
    modal === 'removeIndicators' || modal === 'removeDrawings' || modal === 'removeEverything';
  const drawings = modal !== 'removeIndicators';
  const indicators = modal !== 'removeDrawings';
  const alerts = removing && drawings ? drawingAlerts(client, symbol, new Set(ids)) : [];
  const asks = !never || alerts.length > 0;
  // Under Never, the drawings' alerts are known before anything goes.
  const known = !drawings || read.data !== undefined || read.isError;
  useEffect(() => {
    if (asks || !removing || !known) return;
    closeModal(modal);
    removeObjects(drawings, indicators);
  }, [asks, removing, known, modal, closeModal, drawings, indicators]);
  if (!removing || !asks) return null;
  const what = [
    ...(drawings ? [plural(ids.length, 'drawing')] : []),
    ...(indicators ? [plural(views.length, 'indicator')] : []),
  ].join(' and ');
  const names = indicators && views.length > 0 ? ` (${views.map((v) => v.label).join(', ')})` : '';
  const close = () => {
    closeModal(modal);
  };
  const run = (remove: boolean) => () => {
    close();
    removeObjects(drawings, indicators, { client, alerts, remove });
  };
  const linked = plural(alerts.length, 'alert');
  return (
    <ConfirmDialog
      title={
        modal === 'removeEverything'
          ? 'Remove all drawings and indicators?'
          : `Remove all ${drawings ? 'drawings' : 'indicators'}?`
      }
      message={
        `This removes ${what}${names} from the chart.` +
        (alerts.length > 0
          ? ` The drawings have ${linked}: delete them too, or keep them paused until the drawings are back.`
          : '')
      }
      confirmLabel={alerts.length > 0 ? `Remove ${what} and ${linked}` : `Remove ${what}`}
      alternative={
        alerts.length > 0
          ? { label: `Remove ${what}, keep the alerts`, onSelect: run(false) }
          : undefined
      }
      onCancel={close}
      onConfirm={run(true)}
    />
  );
}
