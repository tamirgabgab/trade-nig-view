/**
 * The Equity compare panel's marks (ES3a, ADR 0109), by bar index of the chart's bars: the
 * purchase ("Buy"), the lookback window shaded with the bar that set the ESPP price ringed, the
 * vest and the 24 months' dates, a sweep case's sale (ES3c), the costs from the purchase on, and
 * the break-even lines (a step that drops on the 24 months' date). One series primitive over the bars; the gain pane gets one
 * with the dates only.
 */
import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesPrimitive,
  SeriesAttachedParameter,
} from 'lightweight-charts';

import { withAlpha } from './theme.ts';

export interface EquityLevel {
  label: string;
  color: string;
  /** The price before the 24 months' date and from it (a step when they differ). */
  before: number;
  after: number;
  dashed: boolean;
}

export interface EquityMarks {
  buy: number;
  /** The lookback window's first bar (null: before the loaded bars), and the bar whose source
   *  set the ESPP price (the min of it and the purchase's; null: not loaded) with that source. */
  lookback: number | null;
  min: number | null;
  minPrice: number;
  /** The vest and the 24 months' bars (null: none, or past the last bar). */
  vest: number | null;
  capital: number | null;
  /** A sweep case's sale bar (ES3c; null: none). */
  sale: number | null;
  levels: readonly EquityLevel[];
}

const SHADE_ALPHA = 0.08;
const FONT = '11px sans-serif';

export class EquityLayer implements ISeriesPrimitive {
  private marks: EquityMarks | null = null;
  private requestUpdate: (() => void) | null = null;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      target.useMediaCoordinateSpace(({ context, mediaSize }) => {
        const marks = this.marks;
        if (marks === null) return;
        const { text, accent } = this.colors();
        const x = (i: number | null) => (i === null ? null : this.indexToX(i));
        const buy = x(marks.buy);
        if (buy === null) return;
        context.font = FONT;
        const vertical = (at: number | null, label: string, dashed: boolean) => {
          if (at === null) return;
          context.strokeStyle = accent;
          context.setLineDash(dashed ? [4, 4] : []);
          context.beginPath();
          context.moveTo(Math.round(at) + 0.5, 0);
          context.lineTo(Math.round(at) + 0.5, mediaSize.height);
          context.stroke();
          if (this.labels) {
            context.fillStyle = text;
            context.fillText(label, at + 3, 12);
          }
        };
        const from = x(marks.lookback) ?? (this.labels ? 0 : null);
        if (this.labels && from !== null) {
          context.fillStyle = withAlpha(accent, SHADE_ALPHA);
          context.fillRect(from, 0, buy - from, mediaSize.height);
        }
        vertical(buy, 'Buy', false);
        vertical(x(marks.vest), 'Vest', false);
        vertical(x(marks.capital), 'Capital track', true);
        vertical(x(marks.sale), 'Sale', false);
        context.setLineDash([]);
        if (!this.labels) return;
        const min = x(marks.min);
        const minY = this.priceToY(marks.minPrice);
        if (min !== null && minY !== null && marks.min !== marks.buy) {
          context.strokeStyle = accent;
          context.beginPath();
          context.arc(min, minY, 4, 0, 2 * Math.PI);
          context.stroke();
        }
        const capital = x(marks.capital) ?? mediaSize.width;
        for (const level of marks.levels) {
          const y1 = this.priceToY(level.before);
          const y2 = this.priceToY(level.after);
          if (y1 === null || y2 === null) continue;
          context.strokeStyle = level.color;
          context.setLineDash(level.dashed ? [4, 4] : []);
          context.beginPath();
          context.moveTo(buy, y1);
          context.lineTo(capital, y1);
          if (capital < mediaSize.width) {
            context.lineTo(capital, y2);
            context.lineTo(mediaSize.width, y2);
          }
          context.stroke();
          context.fillStyle = level.color;
          context.fillText(level.label, buy + 3, y1 - 3);
        }
        context.setLineDash([]);
      });
    },
  };

  private readonly paneView: IPrimitivePaneView = {
    zOrder: () => 'top',
    renderer: () => this.renderer,
  };

  /** `labels`: the main chart's full set; without, the dates only (the gain pane). */
  constructor(
    private readonly indexToX: (index: number) => number | null,
    private readonly priceToY: (price: number) => number | null,
    private readonly colors: () => { text: string; accent: string },
    private readonly labels = true,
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

  set(marks: EquityMarks | null): void {
    this.marks = marks;
    this.requestUpdate?.();
  }
}
