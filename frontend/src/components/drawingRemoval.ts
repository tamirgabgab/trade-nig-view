import type { QueryClient } from '@tanstack/react-query';

import { ALERTS_KEY, alertActions, drawingAlerts } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst, removeAsk } from './askFirst.ts';
import { plural } from './formatNumber.ts';

let flushNow: (() => Promise<void>) | null = null;

/** The drawings' sync (`useDrawingsSync`) registers how to save now; null when it is gone. */
export function setDrawingFlush(flush: (() => Promise<void>) | null): void {
  flushNow = flush;
}

/** Save the loaded drawings now (no debounce) and resolve once saved: an alert on a drawing (LP5)
 *  is made, or put back, only once the server has the drawing. */
export function flushDrawingSave(): Promise<void> {
  return flushNow?.() ?? Promise.resolve();
}

/**
 * Remove drawings (`remove` takes them off the chart and returns their Undo, or null). With no
 * alert on them it asks as Settings › General › Confirm says (`bulk`: a bulk removal). With alerts
 * (LP5, ADR 0154) it always asks, since it is a choice: delete both, or the drawings only (the
 * server pauses their alerts until the drawings are back). Undo puts everything back.
 */
export function removeDrawings(
  client: QueryClient,
  what: string,
  ids: readonly string[],
  remove: () => (() => void) | null,
  bulk = false,
): void {
  const ui = useUiStore.getState();
  const linked = drawingAlerts(client, useDrawingStore.getState().symbol, new Set(ids));
  // The server follows a save of the drawings: the list shows the paused or resumed alerts after.
  const refresh = () => {
    void flushDrawingSave().then(() => client.invalidateQueries({ queryKey: ALERTS_KEY }));
  };
  const failed = (e: unknown) => {
    ui.showToast(`The alerts could not be changed (${errorText(e)})`);
  };
  const drawingsOnly = () => {
    const undo = remove();
    if (undo === null) return;
    if (linked.length > 0) refresh();
    const paused = linked.length > 0 ? `; ${plural(linked.length, 'alert')} paused` : '';
    ui.showToast(`Removed ${what}${paused}`, () => {
      undo();
      if (linked.length > 0) refresh();
    });
  };
  if (linked.length === 0) {
    askFirst(removeAsk(what, drawingsOnly), bulk);
    return;
  }
  const alerts = plural(linked.length, 'alert');
  const actions = alertActions(client);
  ui.setAsk({
    title: `Delete ${what} and ${linked.length === 1 ? 'its alert' : `its ${alerts}`}?`,
    message:
      'Keep the alert and it is paused until the drawing is back. Undo in the next message puts everything back.',
    confirmLabel: 'Delete both',
    alternative: { label: `Delete ${what} only`, run: drawingsOnly },
    run: () => {
      const undo = remove();
      if (undo === null) return;
      Promise.all(linked.map((a) => actions.remove(a.id))).catch(failed);
      ui.showToast(`Removed ${what} and ${alerts}`, () => {
        undo();
        flushDrawingSave()
          .then(() => Promise.all(linked.map((a) => actions.create(a.body))))
          .catch(failed);
      });
    },
  });
}

/** Remove one drawing of the loaded symbol (`removeDrawings`). */
export function removeDrawing(client: QueryClient, id: string, label: string): void {
  removeDrawings(client, label, [id], () => {
    const { remove, restore } = useDrawingStore.getState();
    const removed = remove(id);
    return removed === null
      ? null
      : () => {
          restore(removed);
        };
  });
}
