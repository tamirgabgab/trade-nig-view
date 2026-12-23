/**
 * The Logic analyzer's lanes (LK9, ADR 0221): one waveform per condition of a rule, in a pane of
 * their own under the chart, aligned to its bars. A line that is high while the condition is true
 * and low while it is false, as a digital signal is drawn (LK9b; or filled blocks on a baseline,
 * Settings › Chart); a red band: undecided (a value it reads is missing); nothing: the rule has no
 * such bar. A bus (several lanes read as one value) is a cell a value, crossing where it changes;
 * so is a state machine's lane (LK15), a cell a stay in a state with the state's name.
 * The bar still forming is faint. Under the rule's lane its firings: a full triangle is in the log,
 * a hollow one would have fired, an x did not fire.
 *
 * Zoomed out, a bar is thinner than a pixel: a run is at least one pixel wide, so a one-bar pulse
 * never disappears.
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

export interface LaneWave {
  /** A cell a chart bar: `1` true, `0` false, `-` undecided, ` ` no bar; a bus's: its value, with
   *  an `x` where it is undecided. */
  cells: ArrayLike<string>;
  bus: boolean;
  /** A state machine's: a cell is a state's number, and `-` is not known. */
  states?: {
    names: readonly string[];
    /** The bars on which the state it was in is entered again. */
    again: ReadonlySet<number>;
  };
  /** The user's colour (null: the theme's). */
  color: string | null;
}

export interface LaneView {
  lanes: readonly LaneWave[];
  style: 'wave' | 'filled';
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

/** The runs of equal cells of a lane (none for ` `), split where the forming bar starts and where
 *  a state is entered `again`. */
export function laneRuns(
  cells: ArrayLike<string>,
  forming: number,
  again?: ReadonlySet<number>,
): LaneRun[] {
  const runs: LaneRun[] = [];
  for (let from = 0; from < cells.length;) {
    const state = cells[from] ?? ' ';
    let to = from;
    const goesOn = (at: number) =>
      at < cells.length && cells[at] === state && at !== forming && again?.has(at) !== true;
    while (goesOn(to + 1)) to += 1;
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

/** Whether a line steps up or down into `run` from the one right before it (both decided). */
export const stepsInto = (run: LaneRun, before: LaneRun | undefined): boolean =>
  before?.to === run.from - 1 &&
  before.state !== run.state &&
  ![before.state, run.state].includes('-');

/** A bus's value in `room` characters: cut with a `+` as waveform viewers do, '' when one digit
 *  of it has no room. */
export const fitted = (value: string, room: number): string =>
  value.length <= room ? value : room < 2 ? '' : `${value.slice(0, room - 1)}+`;

/** The rule's lane is stronger than its parts'; the forming bar fades both. */
const RULE_LINE = 2;
const LINE = 1.5;
const RULE_FILL = 0.85;
const FILL = 0.45;
const BAND = 0.22;
const FORMING = 0.4;
const PAD = 3;
/** A bus's crossing, px. */
const SLOPE = 3;
const BUS_FONT = 10;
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
        const { rule, wave, undecided, text, warning, font } = this.colors();
        const { forming, marks, style, lanes } = this.view;
        context.font = `${String(BUS_FONT)}px ${font}`;
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        const letter = (text: string) => context.measureText(text).width / text.length;
        const digit = letter('0');
        this.runs.forEach((runs, lane) => {
          const { bus = false, color = null, states } = lanes[lane] ?? {};
          const widths = states?.names.map(letter);
          const own = color ?? (lane === 0 ? rule : wave);
          const line = lane === 0 ? RULE_LINE : LINE;
          const high = LANE_HEAD + rowOf(lane) * LANE_ROW + PAD;
          const tall = LANE_ROW - 2 * PAD;
          const middle = high + tall / 2;
          runs.forEach((run, k) => {
            const [left, right] = runEdges(run, x0, spacing);
            if (right < 0 || left > mediaSize.width) return;
            const fade = run.from >= forming ? FORMING : 1;
            const unknown =
              bus && states === undefined ? run.state.includes('x') : run.state === '-';
            const ink = withAlpha(unknown ? undecided : own, fade);
            context.fillStyle = ink;
            if (bus) {
              const slope = Math.min(SLOPE, (right - left) / 2);
              context.strokeStyle = ink;
              context.lineWidth = 1;
              context.beginPath();
              context.moveTo(left, middle);
              context.lineTo(left + slope, high);
              context.lineTo(right - slope, high);
              context.lineTo(right, middle);
              context.lineTo(right - slope, high + tall);
              context.lineTo(left + slope, high + tall);
              context.closePath();
              context.stroke();
              // On the part of the cell that is on screen.
              const [from, to] = [Math.max(left, 0), Math.min(right, mediaSize.width)];
              const [name, wide] =
                states === undefined
                  ? [run.state, digit]
                  : [states.names[+run.state] ?? 'x', widths?.[+run.state] ?? digit];
              const value = fitted(name, Math.floor((to - from - 2 * SLOPE) / wide));
              if (!unknown) context.fillStyle = withAlpha(text, fade);
              if (value !== '') context.fillText(value, (from + to) / 2, middle);
            } else if (unknown) {
              context.fillRect(left, middle - 0.5, right - left, 1);
              context.fillStyle = withAlpha(undecided, BAND * fade);
              context.fillRect(left, high, right - left, tall);
            } else if (style === 'filled' && run.state === '1') {
              context.fillStyle = withAlpha(own, (lane === 0 ? RULE_FILL : FILL) * fade);
              context.fillRect(left, high, right - left, tall);
            } else {
              const at = run.state === '1' ? high : high + tall - line;
              context.fillRect(left, at, right - left, line);
              if (style === 'wave' && stepsInto(run, runs[k - 1]))
                context.fillRect(left, high, line, tall);
            }
          });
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
      rule: string;
      wave: string;
      undecided: string;
      text: string;
      warning: string;
      font: string;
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
    this.runs =
      view === null ? [] : view.lanes.map((l) => laneRuns(l.cells, view.forming, l.states?.again));
    this.requestUpdate?.();
  }
}
