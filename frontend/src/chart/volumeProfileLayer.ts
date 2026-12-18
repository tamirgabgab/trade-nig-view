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
import { volumeProfile, type Profile } from '../drawings/volumeProfile.ts';
import { dayStarts } from './sessionBreaks.ts';
import { withAlpha } from './theme.ts';

export interface VolumeProfileView {
  /** The visible range's profile. */
  visible: boolean;
  /** Each day's profile, the day in this zone (intraday only); null: none. */
  sessions: string | null;
  /** The Volume profile drawings' spans (UTC seconds, inclusive). */
  fixed: readonly { from: number; to: number }[];
}

export interface ProfileColors {
  up: string;
  down: string;
  line: string;
}

export const NO_PROFILES: VolumeProfileView = { visible: false, sessions: null, fixed: [] };
/** The visible range's histogram is at most this share of the pane's width. */
const VISIBLE_WIDTH = 0.25;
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
 *  indexes, inclusive); `times` are the bars' UTC seconds, `range` the visible logical range. */
export function profileWindows(
  view: VolumeProfileView,
  times: readonly number[],
  range: { from: number; to: number } | null,
): Placed[] {
  const n = times.length;
  if (n === 0 || range === null) return [];
  const first = Math.max(0, Math.ceil(range.from));
  const last = Math.min(n - 1, Math.floor(range.to));
  const out: Placed[] = [];
  if (view.visible && first <= last) out.push({ from: first, to: last, anchor: 'right' });
  if (view.sessions !== null) {
    const starts = [0, ...dayStarts(times, view.sessions), n];
    for (let k = 0; k + 1 < starts.length; k++) {
      const [from, to] = [starts[k] ?? 0, (starts[k + 1] ?? n) - 1];
      if (to >= first && from <= last) out.push({ from, to, anchor: 'span' });
    }
  }
  for (const span of view.fixed) {
    const from = lowerBound(times, Math.min(span.from, span.to));
    const to = lowerBound(times, Math.max(span.from, span.to) + 1) - 1;
    if (from <= to) out.push({ from, to, anchor: 'span' });
  }
  return out;
}

export interface Placed {
  from: number;
  to: number;
  /** 'right': against the pane's right edge; 'span': inside its bars, from their left. */
  anchor: 'right' | 'span';
}

export class VolumeProfileLayer implements ISeriesPrimitive {
  private view: VolumeProfileView = NO_PROFILES;
  private requestUpdate: (() => void) | null = null;
  private cache = new Map<string, Profile | null>();
  private cachedFor: readonly Bar[] | null = null;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      target.useMediaCoordinateSpace(({ context, mediaSize }) => {
        const range = this.visibleRange();
        for (const window of profileWindows(this.view, this.times(), range)) {
          const profile = this.profile(window.from, window.to);
          if (profile === null) continue;
          const atRight = window.anchor === 'right';
          const xl = atRight ? 0 : this.indexToX(window.from - 0.5);
          const xr = atRight ? 0 : this.indexToX(window.to + 0.5);
          if (xl === null || xr === null) continue;
          const width = atRight ? mediaSize.width * VISIBLE_WIDTH : Math.max(0, xr - xl);
          const [from, to] = atRight ? [mediaSize.width - width, mediaSize.width] : [xl, xr];
          this.drawProfile(
            context,
            profile,
            atRight ? to : from,
            atRight ? -1 : 1,
            width,
            from,
            to,
          );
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

  private profile(from: number, to: number): Profile | null {
    const bars = this.bars();
    // Every scroll is a new visible window: the cache is dropped with new bars or when it grows.
    if (bars !== this.cachedFor || this.cache.size > 500) {
      this.cache = new Map();
      this.cachedFor = bars;
    }
    const key = `${String(from)}:${String(to)}`;
    if (!this.cache.has(key)) this.cache.set(key, volumeProfile(bars, from, to));
    return this.cache.get(key) ?? null;
  }

  private drawProfile(
    context: CanvasRenderingContext2D,
    profile: Profile,
    x0: number,
    sign: 1 | -1,
    width: number,
    lineFrom: number,
    lineTo: number,
  ): void {
    const colors = this.colors();
    const most = Math.max(...profile.rows.map((r) => r.up + r.down));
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
      context.fillRect(sign > 0 ? x0 : x0 - up, y, up, h);
      context.fillStyle = withAlpha(colors.down, alpha);
      context.fillRect(sign > 0 ? x0 + up : x0 - up - down, y, down, h);
    });
    const poc = profile.rows[profile.poc];
    const y = poc === undefined ? null : this.priceToY((poc.low + poc.high) / 2);
    if (y === null) return;
    context.strokeStyle = colors.line;
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(lineFrom, Math.round(y) + 0.5);
    context.lineTo(lineTo, Math.round(y) + 0.5);
    context.stroke();
  }
}
