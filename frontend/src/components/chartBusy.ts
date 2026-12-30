import { useDrawingStore } from '../store/drawingStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useOpenDialogs } from './openDialogs.ts';

/** A replay, a drawing being made or an open dialog is of the chart's symbol: one that comes from
 *  another window waits (DH7). */
export function chartBusy(): boolean {
  const { modal, ask } = useUiStore.getState();
  return (
    modal !== null ||
    ask !== null ||
    useOpenDialogs.getState().count > 0 ||
    useReplayStore.getState().mode !== 'off' ||
    useDrawingStore.getState().tool !== null
  );
}

/** Calls `check` whenever the chart may have become free; returns the stop. */
export function whenBusyMayEnd(check: () => void): () => void {
  const stops = [
    useUiStore.subscribe(check),
    useOpenDialogs.subscribe(check),
    useReplayStore.subscribe(check),
    useDrawingStore.subscribe(check),
  ];
  return () => {
    for (const stop of stops) stop();
  };
}
