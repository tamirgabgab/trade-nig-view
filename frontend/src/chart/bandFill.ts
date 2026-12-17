/**
 * Shading between two lines of one indicator (Bollinger Bands, RSI bands, Ichimoku's cloud): a
 * series primitive attached to the upper line, drawn behind the series from the two value arrays.
 * The arrays may run past the last bar (the cloud ahead, ADR 0176); with a second colour, where the
 * lower line is above the upper one the shading takes it, split exactly where the lines cross.
 */
import type {
  IChartApi,
  Logical,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesPrimitive,
  SeriesAttachedParameter,
  SeriesType,
} from 'lightweight-charts';

type Target = Parameters<NonNullable<IPrimitivePaneRenderer['drawBackground']>>[0];
type Values = readonly (number | null)[];
/** A point of the band in pixels: x, the upper line's y, the lower line's y. */
export type BandPoint = readonly [number, number, number];

export interface BandRun {
  /** The lower line is above the upper one (y grows downward). */
  down: boolean;
  points: BandPoint[];
}

/**
 * The band's points (null: a gap) in runs of one side each; where the two lines cross between two
 * points, both runs end on the crossing point (linear between the points).
 */
export function bandRuns(points: readonly (BandPoint | null)[]): BandRun[] {
  const runs: BandRun[] = [];
  let run: BandRun | null = null;
  let previous: BandPoint | null = null;
  for (const point of points) {
    if (point === null) {
      run = previous = null;
      continue;
    }
    const down = point[2] < point[1];
    if (run !== null && previous !== null && run.down !== down) {
      const before = previous[2] - previous[1];
      const after = point[2] - point[1];
      const t = before / (before - after);
      const x = previous[0] + t * (point[0] - previous[0]);
      const y = previous[1] + t * (point[1] - previous[1]);
      run.points.push([x, y, y]);
      run = { down, points: [[x, y, y]] };
      runs.push(run);
    } else if (run === null) {
      run = { down, points: [] };
      runs.push(run);
    }
    run.points.push(point);
    previous = point;
  }
  return runs.filter((r) => r.points.length > 1);
}

export class BandFill implements ISeriesPrimitive {
  private chart: IChartApi | null = null;
  private series: ISeriesApi<SeriesType> | null = null;
  private requestUpdate: (() => void) | null = null;
  private upper: Values = [];
  private lower: Values = [];
  private color = 'transparent';
  private colorDown: string | null = null;
  private visible = true;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: () => undefined,
    drawBackground: (target) => {
      this.draw(target);
    },
  };

  private readonly view: IPrimitivePaneView = {
    zOrder: () => 'bottom',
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

  /** Values by bar index (as the series data, past the last bar too), the fill colour,
   *  visibility, and the colour where the lower line is above (null: the same colour). */
  set(
    upper: Values,
    lower: Values,
    color: string,
    visible: boolean,
    colorDown: string | null = null,
  ): void {
    this.upper = upper;
    this.lower = lower;
    this.color = color;
    this.colorDown = colorDown;
    this.visible = visible;
    this.requestUpdate?.();
  }

  private draw(target: Target): void {
    const { chart, series } = this;
    if (chart === null || series === null || !this.visible) return;
    const range = chart.timeScale().getVisibleLogicalRange();
    if (range === null) return;
    const from = Math.max(Math.floor(range.from) - 1, 0);
    const to = Math.min(Math.ceil(range.to) + 1, this.upper.length - 1);
    const points: (BandPoint | null)[] = [];
    for (let i = from; i <= to; i++) {
      const upper = this.upper[i];
      const lower = this.lower[i];
      const x = chart.timeScale().logicalToCoordinate(i as Logical);
      const top = upper === null || upper === undefined ? null : series.priceToCoordinate(upper);
      const bottom = lower === null || lower === undefined ? null : series.priceToCoordinate(lower);
      points.push(x === null || top === null || bottom === null ? null : [x, top, bottom]);
    }
    target.useBitmapCoordinateSpace(({ context, horizontalPixelRatio, verticalPixelRatio }) => {
      for (const run of bandRuns(points)) {
        context.fillStyle = run.down ? (this.colorDown ?? this.color) : this.color;
        context.beginPath();
        run.points.forEach(([x, top], i) => {
          if (i === 0) context.moveTo(x * horizontalPixelRatio, top * verticalPixelRatio);
          else context.lineTo(x * horizontalPixelRatio, top * verticalPixelRatio);
        });
        for (let i = run.points.length - 1; i >= 0; i--) {
          const point = run.points[i];
          if (point !== undefined) {
            context.lineTo(point[0] * horizontalPixelRatio, point[2] * verticalPixelRatio);
          }
        }
        context.closePath();
        context.fill();
      }
    });
  }
}
