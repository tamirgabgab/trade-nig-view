/**
 * The Logic analyzer's lanes (LK9, ADR 0221): one waveform per condition of a rule, in a pane of
 * their own under the chart, aligned to its bars. A block: true; a baseline: false; grey dashes in
 * the middle: undecided (a value it reads is missing); nothing: the rule has no such bar. The bar
 * still forming is faint. Under the rule's lane its firings: a full triangle is in the log, a
 * hollow one would have fired, an x did not fire.
 *
 * Zoomed out, a bar is thinner than a pixel: a true run is at least one pixel wide, so a one-bar
 * pulse never disappears.
 */
import type {
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesPrimitive,
  SeriesAttachedParameter,
} from 'lightweight-charts';

import { withAlpha } from './theme.ts';

/** The pane's group, and its rows' heights (the legend's rows sit on the same ones), px. */
export const LANES_GROUP = 'lanes';
/** Where the pane ends, in the engine's `PaneLayout` (the legend is cut there). */
export const LANES_BOTTOM = 'lanes:bottom';
export const LANE_HEAD = 26;
export const LANE_ROW = 18;
/** The marks' row: right under the rule's lane. */
export const MARKS_ROW = 1;

export interface LaneView {
  /** A string a lane, a character a chart bar: `1` true, `0` false, `-` undecided, ` ` no bar. */
  lanes: readonly string[];
  marks: readonly { at: number; kind: 'fired' | 'would' | 'swallowed' }[];
  /** The first bar still forming (the bars' count: none). */
  forming: number;
  /** The pane's rows under its header (the lanes, the marks and a note). */
  rows: number;
}

export interface LaneRun {
  from: number;
  to: number;
  state: string;
}

/** The runs of equal characters of a lane (none for ` `), split where the forming bar starts. */
export function laneRuns(states: string, forming: number): LaneRun[] {
  const runs: LaneRun[] = [];
  for (let from = 0; from < states.length;) {
    const state = states.charAt(from);
    let to = from;
    while (to + 1 < states.length && states.charAt(to + 1) === state && to + 1 !== forming) to += 1;
    if (state !== ' ') runs.push({ from, to, state });
    from = to + 1;
  }
  return runs;
}

/** A run's left and right edge, px: whole pixels, one wide at least. `x0`: the first bar's middle. */
export function runEdges(run: LaneRun, x0: number, spacing: number): [number, number] {
  const left = Math.round(x0 + (run.from - 0.5) * spacing);
  return [left, Math.max(left + 1, Math.round(x0 + (run.to + 0.5) * spacing))];
}

/** The row of a lane: the marks' row comes after the rule's. */
export const rowOf = (lane: number) => (lane < MARKS_ROW ? lane : lane + 1);

/** The rule's lane is stronger than its parts'; the forming bar fades both. */
const RULE_ALPHA = 0.85;
const LANE_ALPHA = 0.45;
const LOW_ALPHA = 0.55;
const FORMING = 0.4;
const PAD = 3;
const MARK = 4.5;
/** Drawn in this order: a firing is never under a mark that is not one. */
const ORDER = { swallowed: 0, would: 1, fired: 2 };

export class LaneLayer implements ISeriesPrimitive {
  private view: LaneView | null = null;
  private runs: LaneRun[][] = [];
  private requestUpdate: (() => void) | null = null;

  private readonly renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      target.useMediaCoordinateSpace(({ context, mediaSize }) => {
        const [x0, x1] = [this.indexToX(0), this.indexToX(1)];
        if (this.view === null || x0 === null || x1 === null) return;
        const spacing = x1 - x0;
        const { accent, muted, text, warning } = this.colors();
        const { forming, marks } = this.view;
        this.runs.forEach((runs, lane) => {
          const top = LANE_HEAD + rowOf(lane) * LANE_ROW;
          for (const run of runs) {
            const [left, right] = runEdges(run, x0, spacing);
            if (right < 0 || left > mediaSize.width) continue;
            const fade = run.from >= forming ? FORMING : 1;
            if (run.state === '1') {
              context.fillStyle = withAlpha(accent, (lane === 0 ? RULE_ALPHA : LANE_ALPHA) * fade);
              context.fillRect(left, top + PAD, right - left, LANE_ROW - 2 * PAD);
            } else if (run.state === '0') {
              context.fillStyle = withAlpha(muted, LOW_ALPHA * fade);
              context.fillRect(left, top + LANE_ROW - PAD - 1, right - left, 1);
            } else {
              context.strokeStyle = withAlpha(muted, LOW_ALPHA * fade);
              context.setLineDash([3, 3]);
              context.beginPath();
              context.moveTo(left, top + LANE_ROW / 2);
              context.lineTo(right, top + LANE_ROW / 2);
              context.stroke();
              context.setLineDash([]);
            }
          }
        });
        const y = LANE_HEAD + (MARKS_ROW + 0.5) * LANE_ROW;
        context.lineWidth = 1.25;
        for (const { at, kind } of marks) {
          const x = x0 + at * spacing;
          if (x < -MARK || x > mediaSize.width + MARK) continue;
          context.beginPath();
          if (kind === 'swallowed') {
            context.strokeStyle = warning;
            const d = MARK - 1;
            context.moveTo(x - d, y - d);
            context.lineTo(x + d, y + d);
            context.moveTo(x + d, y - d);
            context.lineTo(x - d, y + d);
            context.stroke();
          } else {
            context.moveTo(x, y - MARK);
            context.lineTo(x + MARK, y + MARK);
            context.lineTo(x - MARK, y + MARK);
            context.closePath();
            context.fillStyle = context.strokeStyle = text;
            if (kind === 'fired') context.fill();
            context.stroke();
          }
        }
      });
    },
  };

  private readonly paneView: IPrimitivePaneView = {
    zOrder: () => 'normal',
    renderer: () => this.renderer,
  };

  constructor(
    private readonly indexToX: (index: number) => number | null,
    private readonly colors: () => {
      accent: string;
      muted: string;
      text: string;
      warning: string;
    },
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

  /** The pane's height for what is shown, px (0: nothing). */
  get height(): number {
    return this.view === null ? 0 : LANE_HEAD + this.view.rows * LANE_ROW;
  }

  set(view: LaneView | null): void {
    this.view =
      view === null
        ? null
        : { ...view, marks: [...view.marks].sort((a, b) => ORDER[a.kind] - ORDER[b.kind]) };
    this.runs = view === null ? [] : view.lanes.map((s) => laneRuns(s, view.forming));
    this.requestUpdate?.();
  }
}
