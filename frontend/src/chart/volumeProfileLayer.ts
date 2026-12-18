/**
 * Volume profiles (SA1) as one series primitive under the bars: the visible range's (against the
 * pane's right edge), each intraday session's and each Volume profile drawing's (inside its own
 * bars, from their left). The profiles are computed here on draw from the chart's own bars, so
 * they follow the visible range, ADJ, extended hours and the replay cursor with no request;
 * each window's profile is kept until the bars change. Rows are drawn from their two price edges,
 * so a log or Indexed scale needs nothing more.
 */
import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesPrimitive,
  SeriesAttachedParameter,
} from 'lightweight-charts';

import type { Bar } from '../api/bars.ts';
import {
  PROFILE_ROWS,
  VALUE_AREA,
  volumeProfile,
  type Profile,
} from '../drawings/volumeProfile.ts';
import { dayStarts } from './sessionBreaks.ts';
import { withAlpha } from './theme.ts';

export interface VolumeProfileView {
  /** The visible range's profile. */
  visible: boolean;
  /** Each day's profile, the day in this zone (intraday only); null: none. */
  sessions: string | null;
  /** The Volume profile drawings' spans (UTC seconds, inclusive), each with its own rows and
   *  value area (a share). */
  fixed: readonly { from: number; to: number; rows: number; valueArea: number }[];
  /** The visible range's and the sessions' rows and value area (a share), and the share of the
   *  pane's width the visible range's takes at most (Settings › Chart, DEF12). */
  rows: number;
  valueArea: number;
  width: number;
}

export interface ProfileColors {
  up: string;
  down: string;
  line: string;
}

export const NO_PROFILES: VolumeProfileView = {
  visible: false,
  sessions: null,
  fixed: [],
  rows: PROFILE_ROWS,
  valueArea: VALUE_AREA,
  width: 0.25,
};
const VALUE_ALPHA = 0.45;
const OUTSIDE_ALPHA = 0.18;

/** First index with `times[i] >= t` (`times` ascending). */
function lowerBound(times: readonly number[], t: number): number {
  let [lo, hi] = [0, times.length];
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((times[mid] ?? Infinity) < t) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/** The windows to draw: the visible range's, the sessions in view and the drawings' (bar
 *  indexes, inclusive); `times` are the bars' UTC seconds, `range` the visible logical range,
 *  `days` the first bar of each day after the first (the layer keeps them between draws). */
export function profileWindows(
  view: VolumeProfileView,
  times: readonly number[],
  range: { from: number; to: number } | null,
  days: readonly number[] = view.sessions === null ? [] : dayStarts(times, view.sessions),
): Placed[] {
  const n = times.length;
  if (n === 0 || range === null) return [];
  const first = Math.max(0, Math.ceil(range.from));
  const last = Math.min(n - 1, Math.floor(range.to));
  const out: Placed[] = [];
  const { rows, valueArea } = view;
  if (view.visible && first <= last)
    out.push({ from: first, to: last, anchor: 'right', rows, valueArea });
  if (view.sessions !== null) {
    const starts = [0, ...days, n];
    for (let k = 0; k + 1 < starts.length; k++) {
      const [from, to] = [starts[k] ?? 0, (starts[k + 1] ?? n) - 1];
      if (to >= first && from <= last) out.push({ from, to, anchor: 'span', rows, valueArea });
    }
  }
  for (const span of view.fixed) {
    const from = lowerBound(times, Math.min(span.from, span.to));
    const to = lowerBound(times, Math.max(span.from, span.to) + 1) - 1;
    if (from <= to)
      out.push({ from, to, anchor: 'span', rows: span.rows, valueArea: span.valueArea });
  }
  return out;
}

export interface Placed {
  from: number;
  to: number;
  /** 'right': against the pane's right edge; 'span': inside its bars, from their left. */
  anchor: 'right' | 'span';
  rows: number;
  valueArea: number;
}

export class VolumeProfileLayer implements ISeriesPrimitive {
  private view: VolumeProfileView = NO_PROFILES;
  private requestUpdate: (() => void) | null = null;
  private cache = new Map<string, Profile | null>();
  private cachedFor: readonly Bar[] | null = null;
  private daysOf: { times: readonly number[]; zone: string; days: readonly number[] } | null = null;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      target.useMediaCoordinateSpace(({ context, mediaSize }) => {
        const times = this.times();
        const windows = profileWindows(this.view, times, this.visibleRange(), this.days(times));
        for (const window of windows) {
          const profile = this.profile(window);
          if (profile === null) continue;
          if (window.anchor === 'right') {
            const left = mediaSize.width * (1 - this.view.width);
            this.drawProfile(context, profile, left, mediaSize.width, true);
            continue;
          }
          const left = this.indexToX(window.from - 0.5);
          const right = this.indexToX(window.to + 0.5);
          if (left !== null && right !== null)
            this.drawProfile(context, profile, left, right, false);
        }
      });
    },
  };

  private readonly paneView: IPrimitivePaneView = {
    zOrder: () => 'bottom',
    renderer: () => this.renderer,
  };

  constructor(
    private readonly bars: () => readonly Bar[],
    private readonly times: () => readonly number[],
    private readonly visibleRange: () => { from: number; to: number } | null,
    private readonly indexToX: (index: number) => number | null,
    private readonly priceToY: (price: number) => number | null,
    private readonly colors: () => ProfileColors,
  ) {}

  attached({ requestUpdate }: SeriesAttachedParameter): void {
    this.requestUpdate = requestUpdate;
  }

  detached(): void {
    this.requestUpdate = null;
  }

  paneViews(): readonly IPrimitivePaneView[] {
    return [this.paneView];
  }

  set(view: VolumeProfileView): void {
    this.view = view;
    this.requestUpdate?.();
  }

  /** Each day's first bar, worked out again only with new bars or another zone. */
  private days(times: readonly number[]): readonly number[] {
    const zone = this.view.sessions;
    if (zone === null) return [];
    if (this.daysOf?.times !== times || this.daysOf.zone !== zone)
      this.daysOf = { times, zone, days: dayStarts(times, zone) };
    return this.daysOf.days;
  }

  private profile({ from, to, rows, valueArea }: Placed): Profile | null {
    const bars = this.bars();
    // Every scroll is a new visible window: the cache is dropped with new bars or when it grows.
    if (bars !== this.cachedFor || this.cache.size > 500) {
      this.cache = new Map();
      this.cachedFor = bars;
    }
    const key = `${String(from)}:${String(to)}:${String(rows)}:${String(valueArea)}`;
    if (!this.cache.has(key)) this.cache.set(key, volumeProfile(bars, from, to, rows, valueArea));
    return this.cache.get(key) ?? null;
  }

  /** The rows between x `left` and `right`, growing from the right edge or the left one. */
  private drawProfile(
    context: CanvasRenderingContext2D,
    profile: Profile,
    left: number,
    right: number,
    fromRight: boolean,
  ): void {
    const colors = this.colors();
    const most = Math.max(...profile.rows.map((r) => r.up + r.down));
    const width = right - left;
    if (most <= 0 || width <= 0) return;
    profile.rows.forEach((row, k) => {
      const top = this.priceToY(row.high);
      const bottom = this.priceToY(row.low);
      if (top === null || bottom === null) return;
      const y = Math.min(top, bottom);
      const h = Math.max(1, Math.abs(bottom - top) - 1);
      const alpha = k >= profile.valueLow && k <= profile.valueHigh ? VALUE_ALPHA : OUTSIDE_ALPHA;
      const up = (row.up / most) * width;
      const down = (row.down / most) * width;
      context.fillStyle = withAlpha(colors.up, alpha);
      context.fillRect(fromRight ? right - up : left, y, up, h);
      context.fillStyle = withAlpha(colors.down, alpha);
      context.fillRect(fromRight ? right - up - down : left + up, y, down, h);
    });
    const poc = profile.rows[profile.poc];
    const y = poc === undefined ? null : this.priceToY((poc.low + poc.high) / 2);
    if (y === null) return;
    context.strokeStyle = colors.line;
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(left, Math.round(y) + 0.5);
    context.lineTo(right, Math.round(y) + 0.5);
    context.stroke();
  }
}
