/**
 * Session breaks (DEF4, ADR 0124): a thin dashed line before each day's first bar, one series
 * primitive under the bars. The day is the exchange's (UTC for crypto), so the line sits before
 * the pre-market's first bar when ETH is on.
 */
import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesPrimitive,
  SeriesAttachedParameter,
} from 'lightweight-charts';

import { toZoneSeconds } from './timeZone.ts';

const SECONDS_PER_DAY = 86_400;
const DASH = [4, 4];

/** Indexes of the bars (UTC seconds) that open a new day in `timeZone`; never the first bar. */
export function dayStarts(times: readonly number[], timeZone: string): number[] {
  const days = toZoneSeconds(times, timeZone).map((t) => Math.floor(t / SECONDS_PER_DAY));
  return days.flatMap((day, i) => (i > 0 && day !== days[i - 1] ? [i] : []));
}

export class SessionBreakLayer implements ISeriesPrimitive {
  private starts: readonly number[] = [];
  private requestUpdate: (() => void) | null = null;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      target.useBitmapCoordinateSpace(({ context, bitmapSize, horizontalPixelRatio }) => {
        if (this.starts.length === 0) return;
        context.save();
        context.strokeStyle = this.color();
        context.lineWidth = Math.max(1, Math.floor(horizontalPixelRatio));
        context.setLineDash(DASH.map((d) => d * horizontalPixelRatio));
        context.beginPath();
        for (const index of this.starts) {
          const x = this.indexToX(index - 0.5);
          if (x === null) continue;
          const px = Math.round(x * horizontalPixelRatio) + 0.5;
          context.moveTo(px, 0);
          context.lineTo(px, bitmapSize.height);
        }
        context.stroke();
        context.restore();
      });
    },
  };

  private readonly paneView: IPrimitivePaneView = {
    zOrder: () => 'bottom',
    renderer: () => this.renderer,
  };

  constructor(
    private readonly indexToX: (index: number) => number | null,
    private readonly color: () => string,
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

  /** The bars that open a day (`dayStarts`); [] draws none. */
  set(starts: readonly number[]): void {
    this.starts = starts;
    this.requestUpdate?.();
  }
}
