/**
 * A backtest's trades on the chart (P4 B2): a box from each trade's entry bar and price to its
 * exit bar and price, green for a profit and red for a loss, with its net return at its exit end;
 * and markers (an arrow at the entry, a dot at the exit) through the series' markers.
 */
import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesPrimitive,
  SeriesAttachedParameter,
} from 'lightweight-charts';

import type { MarkerSource } from './seriesData.ts';
import { withAlpha } from './theme.ts';

/** A trade by bar index of the chart's bars. */
export interface TradeBox {
  entry: number;
  exit: number;
  entryPrice: number;
  exitPrice: number;
  side: 'long' | 'short';
  /** Net return of the trade (both fills' costs in). */
  ret: number;
}

const FILL_ALPHA = 0.14;
const EDGE_ALPHA = 0.55;

export class TradeLayer implements ISeriesPrimitive {
  private boxes: readonly TradeBox[] = [];
  private requestUpdate: (() => void) | null = null;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      target.useMediaCoordinateSpace(({ context }) => {
        const { up, down } = this.colors();
        context.font = '11px sans-serif';
        for (const box of this.boxes) {
          const x1 = this.indexToX(box.entry);
          const x2 = this.indexToX(box.exit);
          const y1 = this.priceToY(box.entryPrice);
          const y2 = this.priceToY(box.exitPrice);
          if (x1 === null || x2 === null || y1 === null || y2 === null) continue;
          const color = box.ret > 0 ? up : down; // a win is a return above zero (the backend's rule)
          const top = Math.min(y1, y2);
          const width = Math.max(x2 - x1, 1);
          const height = Math.max(Math.abs(y2 - y1), 1);
          context.fillStyle = withAlpha(color, FILL_ALPHA);
          context.fillRect(x1, top, width, height);
          context.strokeStyle = withAlpha(color, EDGE_ALPHA);
          context.strokeRect(x1, top, width, height);
          context.fillStyle = color;
          context.fillText(
            `${box.ret > 0 ? '+' : ''}${(box.ret * 100).toFixed(1)}%`,
            x2 + 3,
            top - 3,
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
    private readonly indexToX: (index: number) => number | null,
    private readonly priceToY: (price: number) => number | null,
    private readonly colors: () => { up: string; down: string },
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

  set(boxes: readonly TradeBox[]): void {
    this.boxes = boxes;
    this.requestUpdate?.();
  }
}

/** The trades' markers over `n` bars: an arrow at each entry (up for a long, down for a short),
 * a dot at each exit in the colour of its result. */
export function tradeSources(
  boxes: readonly TradeBox[],
  n: number,
  colors: { up: string; down: string },
): MarkerSource[] {
  if (boxes.length === 0) return [];
  const row = () => new Array<number | null>(n).fill(null);
  const [long, short, won, lost] = [row(), row(), row(), row()];
  for (const b of boxes) {
    if (b.entry >= 0 && b.entry < n) (b.side === 'long' ? long : short)[b.entry] = 1;
    if (b.exit >= 0 && b.exit < n) (b.ret > 0 ? won : lost)[b.exit] = 1;
  }
  return [
    { values: long, color: colors.up, shape: 'arrowUp', position: 'belowBar' },
    { values: short, color: colors.down, shape: 'arrowDown', position: 'aboveBar' },
    { values: won, color: colors.up, shape: 'circle', position: 'aboveBar' },
    { values: lost, color: colors.down, shape: 'circle', position: 'aboveBar' },
  ];
}
