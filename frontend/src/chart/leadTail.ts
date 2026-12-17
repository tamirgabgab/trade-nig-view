/**
 * The part of a line drawn past the last bar (ADR 0177): an output drawn `k` bars right of its bar
 * (Ichimoku's leading spans) has its last `k` values in the empty slots after the last bar, where
 * no series data can go. A series primitive on the line's own series draws them by bar slot
 * (logical index), from the last bar's value on, and gives their range to the price scale.
 */
import type {
  AutoscaleInfo,
  IChartApi,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  Logical,
  SeriesAttachedParameter,
  SeriesType,
} from 'lightweight-charts';

type Values = readonly (number | null)[];

const DASHES: Record<string, number[]> = { dashed: [6, 6], dotted: [2, 2] };

/** The values (from `start`, one per bar slot) inside the logical range, as [slot, value]. */
export function tailPoints(
  values: Values,
  start: number,
  from: number,
  to: number,
): [number, number][] {
  const points: [number, number][] = [];
  values.forEach((value, i) => {
    const slot = start + i;
    if (value !== null && slot >= from - 1 && slot <= to + 1) points.push([slot, value]);
  });
  return points;
}

export class LeadTail implements ISeriesPrimitive {
  private chart: IChartApi | null = null;
  private series: ISeriesApi<SeriesType> | null = null;
  private requestUpdate: (() => void) | null = null;
  private values: Values = [];
  private start = 0;
  private color = 'transparent';
  private width = 1;
  private dash: number[] = [];
  private visible = true;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      this.draw(target);
    },
  };

  private readonly view: IPrimitivePaneView = {
    renderer: () => this.renderer,
  };

  attached({ chart, series, requestUpdate }: SeriesAttachedParameter): void {
    this.chart = chart;
    this.series = series;
    this.requestUpdate = requestUpdate;
  }

  detached(): void {
    this.chart = null;
    this.series = null;
    this.requestUpdate = null;
  }

  paneViews(): readonly IPrimitivePaneView[] {
    return [this.view];
  }

  /** The values from bar slot `start` on (the last bar's value first), and the line's look. */
  set(
    values: Values,
    start: number,
    color: string,
    width: number,
    lineStyle: string | undefined,
    visible: boolean,
  ): void {
    this.values = values;
    this.start = start;
    this.color = color;
    this.width = width;
    this.dash = DASHES[lineStyle ?? ''] ?? [];
    this.visible = visible;
    this.requestUpdate?.();
  }

  autoscaleInfo(from: Logical, to: Logical): AutoscaleInfo | null {
    if (!this.visible) return null;
    const prices = tailPoints(this.values, this.start, from, to).map(([, value]) => value);
    if (prices.length === 0) return null;
    return { priceRange: { minValue: Math.min(...prices), maxValue: Math.max(...prices) } };
  }

  private draw(target: Parameters<IPrimitivePaneRenderer['draw']>[0]): void {
    const { chart, series } = this;
    if (chart === null || series === null || !this.visible || this.values.length < 2) return;
    const range = chart.timeScale().getVisibleLogicalRange();
    if (range === null) return;
    target.useBitmapCoordinateSpace(({ context, horizontalPixelRatio, verticalPixelRatio }) => {
      context.strokeStyle = this.color;
      context.lineWidth = this.width * horizontalPixelRatio;
      context.setLineDash(this.dash.map((d) => d * horizontalPixelRatio));
      context.beginPath();
      let open = false;
      for (const [slot, value] of tailPoints(this.values, this.start, range.from, range.to)) {
        const x = chart.timeScale().logicalToCoordinate(slot as Logical);
        const y = series.priceToCoordinate(value);
        if (x === null || y === null) continue;
        if (open) context.lineTo(x * horizontalPixelRatio, y * verticalPixelRatio);
        else context.moveTo(x * horizontalPixelRatio, y * verticalPixelRatio);
        open = true;
      }
      context.stroke();
    });
  }
}
