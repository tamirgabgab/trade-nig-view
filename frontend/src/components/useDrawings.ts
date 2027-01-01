import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef } from 'react';
import { create } from 'zustand';

import { ApiError } from '../api/client.ts';
import { drawingsQuery, fetchDrawings, saveDrawings } from '../api/drawings.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { DrawingManager, TOOL_LABELS } from '../drawings/manager.ts';
import type { Drawing } from '../drawings/types.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { onPhone } from '../store/onPhone.ts';
import { listen, post } from '../store/windowLink.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { selectModalOpen, useUiStore } from '../store/uiStore.ts';
import { removeDrawing, setDrawingFlush } from './drawingRemoval.ts';
import { symbolName } from './symbolName.ts';

/** Saves wait this long after the last change (a drag is many changes). */
export const SAVE_DELAY_MS = 600;

/**
 * Load the symbol's drawings when it changes and save edits (debounced) on top of the revision
 * read. A save that lost a race (409) reloads the drawings and says so; any pending save of the
 * previous symbol is flushed before switching.
 */
export function useDrawingsSync(symbol: string): void {
  const edits = useDrawingStore((s) => s.edits);
  const loaded = useDrawingStore((s) => s.symbol);

  // The other charts show a symbol's drawings as last seen here, edits included (G9).
  useEffect(
    () =>
      useDrawingStore.subscribe((s) => {
        if (s.symbol !== null) useSeenDrawings.setState({ [s.symbol]: s.drawings });
      }),
    [],
  );

  // A phone only shows them, and keeps them with what else it read (PH4).
  const phone = onPhone();
  const shown = useQuery({ ...drawingsQuery(symbol), enabled: phone }).data;
  useEffect(() => {
    if (!phone) return;
    const { load, unload } = useDrawingStore.getState();
    if (shown === undefined) unload();
    else load(shown.symbol, shown.revision, shown.drawings);
  }, [phone, shown]);

  useEffect(() => {
    if (phone) return;
    // The previous symbol's drawings must not show (or be edited) on this one meanwhile.
    useDrawingStore.getState().unload();
    const controller = new AbortController();
    fetchDrawings(symbol, controller.signal).then(
      (doc) => {
        useDrawingStore.getState().load(doc.symbol, doc.revision, doc.drawings);
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        useDrawingStore.getState().load(symbol, 0, []);
        const reason = error instanceof Error ? error.message : String(error);
        useUiStore
          .getState()
          .showError(`Could not load the drawings of ${symbolName(symbol)} (${reason})`);
      },
    );
    return () => {
      controller.abort();
    };
  }, [symbol, phone]);

  // One save at a time: each builds on the revision the previous one returned. A change made
  // while a save is in flight is saved right after it; so are the drawings a symbol switch left.
  const inFlight = useRef(false);
  const running = useRef<Promise<void>>(Promise.resolve());
  const queue = useRef<(Snapshot | 'latest')[]>([]);
  const save = useCallback((left?: Snapshot) => {
    const waiting = queue.current;
    if (left !== undefined || waiting.at(-1) !== 'latest') waiting.push(left ?? 'latest');
    if (inFlight.current) return;
    inFlight.current = true;
    running.current = (async () => {
      // The revision each symbol's last save returned (null: it failed, and a 409 reloaded it).
      const revisions = new Map<string, number | null>();
      for (let item = waiting.shift(); item !== undefined; item = waiting.shift()) {
        const snapshot = item === 'latest' ? loadedDrawings() : item;
        if (snapshot === null) continue;
        const known = revisions.get(snapshot.owner);
        if (known === null) continue;
        const revision = await saveOnce(
          known === undefined ? snapshot : { ...snapshot, revision: known },
        );
        revisions.set(snapshot.owner, revision);
      }
      inFlight.current = false;
    })();
  }, []);

  // A symbol switch (or unmount) with a save still pending: save the drawings as they are now,
  // before the new symbol's are loaded. Declared before the debounce so its cleanup runs first.
  const pending = useRef<number | undefined>(undefined);
  useEffect(
    () => () => {
      if (pending.current === undefined) return;
      window.clearTimeout(pending.current);
      pending.current = undefined;
      save(loadedDrawings() ?? undefined);
    },
    [symbol, save],
  );

  useEffect(() => {
    // Always a save: an edit made in this tick (an Undo's restore) has no debounce armed yet.
    setDrawingFlush(() => {
      window.clearTimeout(pending.current);
      pending.current = undefined;
      save();
      return running.current;
    });
    return () => {
      setDrawingFlush(null);
    };
  }, [save]);

  // Debounced save after each change of the loaded drawings.
  useEffect(() => {
    if (edits === 0 || loaded === null) return;
    pending.current = window.setTimeout(() => {
      pending.current = undefined;
      save();
    }, SAVE_DELAY_MS);
    return () => {
      window.clearTimeout(pending.current);
      pending.current = undefined;
    };
  }, [edits, loaded, save]);

  // Saved in another window (DH7): this one shows them, and its next save builds on them. An edit
  // not saved yet stays, and its save says that the drawings changed.
  useEffect(
    () =>
      listen((m) => {
        if (m.kind !== 'drawings') return;
        const owned = () => useDrawingStore.getState().symbol === m.symbol;
        if (!owned() && useSeenDrawings.getState()[m.symbol] === undefined) return;
        fetchDrawings(m.symbol).then(
          (doc) => {
            const { revision, selectedId, load, select } = useDrawingStore.getState();
            if (!owned()) useSeenDrawings.setState({ [doc.symbol]: doc.drawings });
            else if (
              doc.revision > revision &&
              pending.current === undefined &&
              !inFlight.current
            ) {
              load(doc.symbol, doc.revision, doc.drawings);
              if (doc.drawings.some((d) => d.id === selectedId)) select(selectedId);
            }
          },
          () => undefined, // what is shown stays, and the next save says the drawings changed
        );
      }),
    [],
  );
}

/** Each symbol's drawings as last seen in this window. */
const useSeenDrawings = create<Partial<Record<string, readonly Drawing[]>>>()(() => ({}));

const NONE: readonly Drawing[] = [];

/**
 * `symbol`'s drawings on a chart other than the active one (G9), read-only: the drawing store's
 * while it holds that symbol, else as last seen here (loaded once when never seen).
 */
export function useSymbolDrawings(symbol: string, enabled: boolean): readonly Drawing[] {
  const live = useDrawingStore((s) => (s.symbol === symbol ? s.drawings : null));
  const seen = useSeenDrawings((s) => s[symbol]);
  const known = live !== null || seen !== undefined;
  useEffect(() => {
    if (!enabled || known) return;
    const controller = new AbortController();
    fetchDrawings(symbol, controller.signal).then(
      (doc) => {
        useSeenDrawings.setState({ [doc.symbol]: doc.drawings });
      },
      () => undefined, // none shown: the chart that edits them reports a failed load
    );
    return () => {
      controller.abort();
    };
  }, [enabled, known, symbol]);
  return live ?? seen ?? NONE;
}

/** A symbol's drawings to save, on the revision they were read at. */
interface Snapshot {
  owner: string;
  revision: number;
  drawings: readonly Drawing[];
}

/** The loaded drawings (null: none loaded). */
function loadedDrawings(): Snapshot | null {
  const { symbol, revision, drawings } = useDrawingStore.getState();
  return symbol === null ? null : { owner: symbol, revision, drawings };
}

/** Save drawings once: the new revision, or null when it failed (a toast says why). */
async function saveOnce({ owner, revision, drawings }: Snapshot): Promise<number | null> {
  try {
    const doc = await saveDrawings(owner, revision, drawings);
    if (useDrawingStore.getState().symbol === doc.symbol) {
      useDrawingStore.getState().saved(doc.revision);
    }
    post({ kind: 'drawings', symbol: doc.symbol });
    return doc.revision;
  } catch (error: unknown) {
    const ui = useUiStore.getState();
    if (error instanceof ApiError && error.status === 409) {
      const fresh = await fetchDrawings(owner).catch(() => null);
      if (fresh !== null && useDrawingStore.getState().symbol === owner) {
        useDrawingStore.getState().load(fresh.symbol, fresh.revision, fresh.drawings);
      }
      ui.showToast('The drawings were changed in another window; showing that version');
    } else {
      const reason = error instanceof Error ? error.message : String(error);
      ui.showError(`Could not save the drawings (${reason})`);
    }
    return null;
  }
}

/** A stable callback for ChartView's engine: runs a DrawingManager on it while it exists. */
export function useDrawingManager(): (engine: ChartEngine | null) => void {
  const client = useQueryClient();
  const manager = useRef<DrawingManager | null>(null);
  useEffect(
    () => () => {
      manager.current?.dispose();
    },
    [],
  );
  return useCallback(
    (engine: ChartEngine | null) => {
      manager.current?.dispose();
      manager.current =
        engine === null
          ? null
          : new DrawingManager(engine, useDrawingStore, {
              blocked: () =>
                onPhone() || // shown there, and never moved by a finger
                selectModalOpen(useUiStore.getState()) ||
                useUiStore.getState().equityPick ||
                useUiStore.getState().anchorPick !== null ||
                useReplayStore.getState().mode === 'picking',
              openSettings: (id) => {
                useUiStore.getState().openDrawingSettings(id);
              },
              removed: (label, undo) => {
                useUiStore.getState().showToast(`Removed ${label}`, undo);
              },
              erase: (id) => {
                const drawing = useDrawingStore.getState().drawings.find((d) => d.id === id);
                if (drawing !== undefined) removeDrawing(client, id, TOOL_LABELS[drawing.type]);
              },
              created: (drawing) => {
                const tab =
                  drawing.type === 'stats_range'
                    ? 'stats'
                    : drawing.type === 'trade_plan'
                      ? 'tradeplan'
                      : null;
                if (tab === null) return;
                // Show the tool's tab (never closes it; a tab shown below stays there).
                useUiStore.getState().openSidebar(tab);
              },
            });
    },
    [client],
  );
}
