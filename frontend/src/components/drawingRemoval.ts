import type { QueryClient } from '@tanstack/react-query';

import { ALERTS_KEY, alertActions, drawingAlerts, type Alert } from '../api/alerts.ts';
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
 * What removing drawings does to their `alerts` (LP5): `remove` deletes them; otherwise the server,
 * following the save, pauses them. Returns the Undo: the alerts posted again once the drawings are
 * saved back, or the list read again.
 */
export function settleAlerts(client: QueryClient, alerts: Alert[], remove: boolean): () => void {
  if (alerts.length === 0) return () => undefined;
  const failed = (e: unknown) => {
    useUiStore.getState().showToast(`The alerts could not be changed (${errorText(e)})`);
  };
  const refresh = () => {
    void flushDrawingSave().then(() => client.invalidateQueries({ queryKey: ALERTS_KEY }));
  };
  if (!remove) {
    refresh();
    return refresh;
  }
  const actions = alertActions(client);
  Promise.all(alerts.map((a) => actions.remove(a.id))).catch(failed);
  return () => {
    flushDrawingSave()
      .then(() => Promise.all(alerts.map((a) => actions.create(a.body))))
      .catch(failed);
  };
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
  const run = (deleteAlerts: boolean) => () => {
    const undo = remove();
    if (undo === null) return;
    const undoAlerts = settleAlerts(client, linked, deleteAlerts);
    const alerts = plural(linked.length, 'alert');
    const outcome =
      linked.length === 0 ? '' : deleteAlerts ? ` and ${alerts}` : `; ${alerts} paused`;
    ui.showToast(`Removed ${what}${outcome}`, () => {
      undo();
      undoAlerts();
    });
  };
  if (linked.length === 0) {
    askFirst(removeAsk(what, run(false)), bulk);
    return;
  }
  ui.setAsk({
    title: `Delete ${what} and ${linked.length === 1 ? 'its alert' : `its ${plural(linked.length, 'alert')}`}?`,
    message:
      'Keep the alert and it is paused until the drawing is back. Undo in the next message puts everything back.',
    confirmLabel: 'Delete both',
    alternative: { label: `Delete ${what} only`, run: run(false) },
    run: run(true),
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

/** Remove every drawing of Claude's (XY10) on the loaded symbol: one undo step, their alerts as
 *  any drawing's (`removeDrawings`). */
export function removeClaudeDrawings(client: QueryClient): void {
  const { drawings, symbol } = useDrawingStore.getState();
  const ids = drawings.filter((d) => d.author === 'claude').map((d) => d.id);
  if (ids.length === 0) return;
  const what = plural(ids.length, 'Claude drawing');
  removeDrawings(
    client,
    what,
    ids,
    () => {
      const store = useDrawingStore.getState();
      if (store.symbol !== symbol) return null;
      const gone = new Set(ids);
      const removed = store.drawings.flatMap((drawing, index) =>
        gone.has(drawing.id) ? [{ drawing, index, symbol }] : [],
      );
      store.replaceAll(store.drawings.filter((d) => !gone.has(d.id)));
      return () => {
        // Back where they were, before any drawn since (as `restoreAll`).
        for (const r of removed) useDrawingStore.getState().restore(r);
      };
    },
    true,
  );
}
