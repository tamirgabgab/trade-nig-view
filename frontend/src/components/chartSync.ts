import type { LogicalRange } from '../chart/seriesData.ts';
import {
  barAtSpan,
  barSpan,
  fromTimeRange,
  toTimeRange,
  type TimeRange,
} from '../chart/syncTime.ts';
import { shownCharts, useWorkspaceStore } from '../store/workspaceStore.ts';

/**
 * The crosshair and the visible time span the shown charts share (G9, ADR 0085), by time: one
 * chart's bars map onto another's through `syncTime`. One chart drives at a time, the one under
 * the pointer, else the active one; only its moves are passed on, so a chart moved by the others
 * never echoes back. A single chart shares nothing (it behaves as before G9).
 */

/** What a chart gives the others. */
export interface SyncMember {
  /** Its bar starts on the UTC clock and its nominal bar length (`syncTime`). */
  clock(): { starts: readonly number[]; length: number };
  /** Mark bar `index` under another chart's crosshair (null: none). */
  follow(index: number | null): void;
  /** Show this logical range. */
  show(range: LogicalRange): void;
}

const members = new Map<number, SyncMember>();
/** The chart under the pointer. */
let pointer: number | null = null;
/** The span the charts share: the driving chart's latest. */
let shared: TimeRange | null = null;

const sync = () => useWorkspaceStore.getState().sync;
const several = () => shownCharts(useWorkspaceStore.getState()) > 1;

/** Chart `slot` takes part while it is shown; returns the leave function. */
export function joinChartSync(slot: number, member: SyncMember): () => void {
  members.set(slot, member);
  return () => {
    if (members.get(slot) !== member) return;
    members.delete(slot);
    if (pointer === slot) pointer = null;
  };
}

/** The pointer entered chart `slot` (null: it left the charts). */
export function setPointerChart(slot: number | null): void {
  if (slot === pointer) return;
  if (pointer !== null) shareHover(pointer, null);
  pointer = slot;
  // Its own crosshair from now on.
  if (slot !== null) members.get(slot)?.follow(null);
}

/** Chart `slot`'s crosshair moved to bar `index`: the others mark the bar at that time. */
export function shareHover(slot: number, index: number | null): void {
  if (slot !== pointer || !several() || !sync().crosshair) return;
  const from = members.get(slot)?.clock();
  const span =
    from === undefined || index === null ? null : barSpan(from.starts, index, from.length);
  for (const [other, member] of members) {
    if (other === slot) continue;
    const { starts, length } = member.clock();
    member.follow(span === null ? null : barAtSpan(starts, length, span));
  }
}

function sharedOn(member: SyncMember): LogicalRange | null {
  const { starts, length } = member.clock();
  return shared === null || starts.length === 0 ? null : fromTimeRange(starts, length, shared);
}

/** Chart `slot` shows `range`: when it drives, the others show the same time span. */
export function shareRange(slot: number, range: LogicalRange | null): void {
  const driver = pointer ?? useWorkspaceStore.getState().active;
  const from = members.get(slot)?.clock();
  if (range === null || slot !== driver || from === undefined || from.starts.length === 0) return;
  // Kept with one chart too: a chart shown next takes it.
  shared = toTimeRange(from.starts, from.length, range);
  if (!several() || !sync().time) return;
  for (const [other, member] of members) {
    const shown = other === slot ? null : sharedOn(member);
    if (shown !== null) member.show(shown);
  }
}

/** The span chart `slot` takes with new bars (another symbol, a chart just shown); null: none. */
export function sharedRange(slot: number): LogicalRange | null {
  const member = members.get(slot);
  return member === undefined || !several() || !sync().time ? null : sharedOn(member);
}
