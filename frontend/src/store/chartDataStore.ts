import { create } from 'zustand';

import type { MarkGroup } from '../components/useChartMarks.ts';

import type { Bar } from '../api/bars.ts';
import type { Gap } from '../api/analysis.ts';
import type { SeriesQuery } from '../api/indicators.ts';
import type { LogicalRange } from '../chart/seriesData.ts';
import type { IndicatorView } from '../components/useChartIndicators.ts';
import type { CursorBars } from '../components/useCursors.ts';

/** What the chart shows, for the panels outside it (Data Window, Gaps, the indicators dialog). */
export interface ChartData {
  bars: readonly Bar[];
  decimals: number;
  hasVolume: boolean;
  /** Beside the volume where it is not shares (`volumeUnit`). */
  volumeUnit?: string;
  views: readonly IndicatorView[];
  gaps: readonly Gap[];
  /** The data set the bars come from (the indicators dialog's preview computes on it). */
  series?: SeriesQuery | null;
  /** The exchange's time zone: a cursor's day is the exchange's. */
  zone?: string;
  /** The bars the cursors A and B stand on (WV2). */
  cursors?: CursorBars;
  /** The bars on screen now, as (fractional) indexes. */
  visible?: () => LogicalRange | null;
}

export interface ChartDataState {
  data: ChartData | null;
  /** Bar under the crosshair; null when it is off the data. */
  hoverIndex: number | null;
  /** A request to scroll the chart to a bar (the Gaps panel); `seq` makes repeats distinct. With
   *  `day`, `time` is a 'YYYY-MM-DD' day: the first bar on or after it (the calendar, LP1). */
  focus: { time: Bar['time']; seq: number; day?: boolean } | null;
  setData: (data: ChartData) => void;
  setHoverIndex: (index: number | null) => void;
  focusBar: (time: Bar['time']) => void;
  focusDay: (day: string) => void;
  /** The marker groups the Object tree hides (LP2), on every chart, for this session. */
  hiddenMarks: ReadonlySet<MarkGroup>;
  toggleMarks: (group: MarkGroup) => void;
}

/** Not persisted: the chart publishes it, the side panels read it. */
export const useChartDataStore = create<ChartDataState>()((set) => ({
  data: null,
  hoverIndex: null,
  focus: null,
  setData: (data) => {
    set({ data });
  },
  setHoverIndex: (hoverIndex) => {
    set({ hoverIndex });
  },
  focusBar: (time) => {
    set((s) => ({ focus: { time, seq: (s.focus?.seq ?? 0) + 1 } }));
  },
  hiddenMarks: new Set(),
  toggleMarks: (group) => {
    set((s) => {
      const hidden = new Set(s.hiddenMarks);
      if (!hidden.delete(group)) hidden.add(group);
      return { hiddenMarks: hidden };
    });
  },
  focusDay: (day) => {
    set((s) => ({ focus: { time: day, seq: (s.focus?.seq ?? 0) + 1, day: true } }));
  },
}));
