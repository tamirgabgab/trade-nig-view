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
 * chart's bars map onto another's through `syncTime`. The chart under the pointer leads the
 * crosshair. The active chart leads the span (its keys, buttons and replay steps), except while a
 * wheel or a drag moves another one; only the leader's moves are passed on, so a chart moved by
 * the others never echoes back. A single chart shares nothing (it behaves as before G9).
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

/** How long a wheel or a drag on a chart other than the active one leads the span after it. */
const MOVE_MS = 300;

const members = new Map<number, SyncMember>();
/** The chart under the pointer. */
let pointer: number | null = null;
/** The other charts mark a bar of the pointer's chart. */
let following = false;
/** The chart a wheel or a drag moved last, and until when it leads the span. */
let moved = { slot: -1, until: 0 };
/** The span the charts share: the leading chart's latest. */
let shared: TimeRange | null = null;

const sync = () => useWorkspaceStore.getState().sync;
const several = () => shownCharts(useWorkspaceStore.getState()) > 1;

/** The other charts stop marking `slot`'s bar. */
function letGo(slot: number): void {
  following = false;
  for (const [other, member] of members) if (other !== slot) member.follow(null);
}

/** Chart `slot` takes part while it is shown; returns the leave function. */
export function joinChartSync(slot: number, member: SyncMember): () => void {
  members.set(slot, member);
  return () => {
    if (members.get(slot) !== member) return;
    if (pointer === slot) setPointerChart(null);
    members.delete(slot);
  };
}

/** The pointer entered chart `slot` (null: it left the charts). */
export function setPointerChart(slot: number | null): void {
  if (slot === pointer) return;
  pointer = slot;
  following = false;
  // Every chart starts over: the one entered from its own crosshair, the others from its marks.
  for (const member of members.values()) member.follow(null);
}

/** Of several charts, only the one under the pointer reports its own crosshair: another's own
 *  report is the mark it was given, coming back from the chart a frame late. */
export function ownsCrosshair(slot: number): boolean {
  return pointer === slot || !several();
}

/** Chart `slot`'s crosshair moved to bar `index`: the others mark the bar at that time. */
export function shareHover(slot: number, index: number | null): void {
  if (slot !== pointer) return;
  const from = members.get(slot)?.clock();
  // Off the bars, or the sync turned off meanwhile: the others let go.
  if (index === null || from === undefined || !several() || !sync().crosshair) {
    if (following) letGo(slot);
    return;
  }
  const span = barSpan(from.starts, index, from.length);
  following = true;
  for (const [other, member] of members) {
    if (other === slot) continue;
    const { starts, length } = member.clock();
    member.follow(barAtSpan(starts, length, span));
  }
}

/** A wheel or a drag moves chart `slot`: it leads the span until a moment after. */
export function moveChart(slot: number): void {
  moved = { slot, until: performance.now() + MOVE_MS };
}

function sharedOn(member: SyncMember): LogicalRange | null {
  const { starts, length } = member.clock();
  return shared === null || starts.length === 0 ? null : fromTimeRange(starts, length, shared);
}

/** Chart `slot` shows `range`: when it leads, the others show the same time span. */
export function shareRange(slot: number, range: LogicalRange | null): void {
  const leader = performance.now() < moved.until ? moved.slot : useWorkspaceStore.getState().active;
  const from = members.get(slot)?.clock();
  if (range === null || slot !== leader || from === undefined || from.starts.length === 0) return;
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
