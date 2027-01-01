import { ChevronDown, ChevronRight, ChevronsRight, Pencil } from 'lucide-react';
import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';

import {
  extendedHoursOn,
  isIntraday,
  isSecondInterval,
  useBarHistory,
  useCompareBars,
  volumeUnit,
  type Bar,
} from '../api/bars.ts';
import type { Alert } from '../api/alerts.ts';
import { useRunResult } from '../api/savedRuns.ts';
import { usePractice } from '../api/practice.ts';
import { useLiveStore } from '../api/live.ts';
import { hasNews, useNews } from '../api/news.ts';
import { symbolLine, useSymbols } from '../api/market.ts';
import {
  CHUNK_S,
  chunksOf,
  SPREAD_COLOR,
  useRequestSpreadProfile,
  useSpread,
} from '../api/spread.ts';
import { hasMinuteBars, isPair, isSynthetic, PLACEHOLDER_PREFIX } from '../api/synthetic.ts';
import { SIGNAL_KINDS } from '../api/strategies.ts';
import { drawsLine, transformFor } from '../chart/chartTypes.ts';
import { useGaps } from '../api/analysis.ts';
import {
  EQUITY_GROUP,
  type ChartEngine,
  type ChartPointer,
  type CompareBars,
  type IndicatorLine,
  type PaneLayout,
} from '../chart/ChartEngine.ts';
import type { ForecastView } from '../chart/forecastLayer.ts';
import type { EquityMarks } from '../chart/equityLayer.ts';
import { LANES_BOTTOM, LANES_GROUP, type LaneView } from '../chart/laneLayer.ts';
import type { GapZone } from '../chart/gapLayer.ts';
import { NO_PROFILES, type VolumeProfileView } from '../chart/volumeProfileLayer.ts';
import { PROFILE_ROWS, VALUE_AREA } from '../drawings/volumeProfile.ts';
import { paneDecimals, type LogicalRange } from '../chart/seriesData.ts';
import type { CostLine, EventMark } from '../chart/eventMarks.ts';
import type { NewsMark, SignalMark } from '../chart/signalMarkers.ts';
import { barSpan, barStarts, closedBy, intervalSeconds } from '../chart/syncTime.ts';
import { zoneOffsetSeconds } from '../chart/timeZone.ts';
import type { TradeBox } from '../chart/tradeLayer.ts';
import {
  barSeconds,
  logicalRangeFrom,
  RANGE_INTERVAL,
  rangeStart,
  restoreRange,
  saveRange,
} from '../chart/visibleRange.ts';
import { DEFAULT_SYMBOL, useChartStore, type ChartSettings } from '../store/chartStore.ts';
import { useIndicatorStore, type IndicatorInstance } from '../store/indicatorStore.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartLoad } from '../store/chartLoad.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { useForecastOriginStore } from '../store/forecastOriginStore.ts';
import { clearPending, pendingRange, useLayoutStore } from '../store/layoutStore.ts';
import { useNewsStore } from '../store/newsStore.ts';
import { onPhone } from '../store/onPhone.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { registerStretcher, registerViewCapture, scheduleSave } from '../store/layoutSync.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useStructureStore } from '../store/structureStore.ts';
import { useShownTheme, useTerminal } from './useShownTheme.ts';
import { EMPHASIS_MS, showsTab, useUiStore } from '../store/uiStore.ts';
import {
  activateChart,
  shownCharts,
  updateChart,
  useChartInstances,
  useChartSetting,
  useWorkspaceStore,
} from '../store/workspaceStore.ts';
import { NO_DRAWINGS, type DrawingView } from '../drawings/types.ts';
import styles from './ChartArea.module.css';
import { ChartNavigator } from './ChartNavigator.tsx';
import { ChartView, type FocusRequest } from './ChartView.tsx';
import { IconButton } from './IconButton.tsx';
import { MINUTE_INTERVALS } from './intervals.ts';
import { IndicatorLegend } from './IndicatorLegend.tsx';
import { IndicatorSettingsPanel } from './IndicatorSettingsPanel.tsx';
import { CorporateActionsBadge } from './CorporateActionsBadge.tsx';
import { NewsToggle } from './NewsToggle.tsx';
import { ChartBackdrop } from './ChartBackdrop.tsx';
import { ChartContextMenu } from './ChartContextMenu.tsx';
import { CompareLegend } from './CompareLegend.tsx';
import { PeriodLegend } from './PeriodLegend.tsx';
import { DrawingFloatToolbar } from './DrawingFloatToolbar.tsx';
import { DrawingSettingsPanel } from './DrawingSettingsPanel.tsx';
import { formatBarTime, localDate } from './formatClock.ts';
import { NextEventChip } from './NextEventChip.tsx';
import { historyDepth } from './historyDepth.ts';
import { ForecastTooltip } from './ForecastTooltip.tsx';
import { forecastView } from './forecastView.ts';
import { useChartForecast } from './useChartForecast.ts';
import { DEFAULT_EXCHANGE_ZONE, openMark, useChartMarks } from './useChartMarks.ts';
import { useChartSignals } from './useChartSignals.ts';
import { usePracticeQuery } from './usePracticeQuery.ts';
import { RemoveConfirm } from './RemoveConfirm.tsx';
import { LaneLegend } from './LaneLegend.tsx';
import { LegendOHLC } from './LegendOHLC.tsx';
import { EquityBadge } from './EquityBadge.tsx';
import { HaltBadge } from './HaltBadge.tsx';
import { MarketStatus } from './MarketStatus.tsx';
import { neverCloses } from './marketHours.ts';
import { SpreadLegend } from './SpreadLegend.tsx';
import { EquityLegend } from './EquityLegend.tsx';
import { useAnchorPick } from './useAnchorPick.ts';
import { useEquityCompareChart } from './useEquityCompareChart.ts';
import { useFind } from './useFind.ts';
import { SymbolNoteLine } from './SymbolNoteLine.tsx';
import { SyntheticBadge } from './SyntheticBadge.tsx';
import { legendValues } from './legendValues.ts';
import { presentLines } from './presentLines.ts';
import { useSmallChart } from './useSmallChart.ts';
import { format, plural, priceDigits } from './formatNumber.ts';
import { usePresence } from './usePresence.ts';
import {
  joinChartSync,
  moveChart,
  ownsCrosshair,
  remark,
  setPointerChart,
  shareHover,
  shareRange,
  sharedRange,
} from './chartSync.ts';
import { useChartIndicators } from './useChartIndicators.ts';
import { useLogicLanes } from './useLogicLanes.ts';
import { useChartSnapshot } from './useChartSnapshot.ts';
import { useLiveBar } from './useLiveBar.ts';
import { useAlertLines } from './useAlertLines.ts';
import { useCursors } from './useCursors.ts';
import { usePeriods } from './usePeriods.ts';
import { useDrawingManager, useSymbolDrawings } from './useDrawings.ts';
import { useDelayedFlag } from './useDelayedFlag.ts';
import { altKey, stepsReplay } from './keyTarget.ts';
import { ReplayBar } from './ReplayBar.tsx';
import { useGlobalHotkey } from './useGlobalHotkey.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { datesIn } from './calendar.ts';

interface ChartAreaProps {
  /** The chart's place in the grid (G9); the only one by default. */
  slot?: number;
}

const DEFAULT_DECIMALS = 2;
/** Room the forecast tooltip needs right of and below the pointer (else it flips). */
const TOOLTIP_ROOM = { width: 230, height: 190 };
/** Bars a forecast needs before its origin, plus k (the backend's MIN_TRAIN 60 + HAR 22 + 1). */
const MIN_FORECAST_BARS = 83;
/** Load the next older page when fewer than this many bars are left of the viewport. */
export const LOAD_OLDER_THRESHOLD = 50;
/** Loaders: nothing for fast loads, a thin progress bar after this delay, a skeleton after 1 s. */
const PROGRESS_DELAY_MS = 150;
const SKELETON_DELAY_MS = 1000;
/** Regime as the chart's background (ER2): the indicator at its defaults, kept off the legend. */
const REGIME_BACKDROP: readonly IndicatorInstance[] = [
  { uid: 'backdrop-regime', id: 'regime', params: {}, styles: {}, visible: true },
];
const NO_INSTANCES: readonly IndicatorInstance[] = [];

/**
 * One chart of the grid (G9, ADR 0085) with its legend: its symbol, interval, settings and
 * indicators (the chart and indicator stores' when it is the active one). The toolbar, panels,
 * hotkeys, replay, forecast, signals and trades act on the active chart; a click or focus in
 * another makes it the active one. Memoised: it re-renders from its own stores only.
 */
export const ChartArea = memo(function ChartArea({ slot = 0 }: ChartAreaProps) {
  const active = useWorkspaceStore((s) => s.active === slot);
  const several = useWorkspaceStore((s) => shownCharts(s) > 1);
  const symbol = useChartSetting(slot, 'symbol');
  const interval = useChartSetting(slot, 'interval');
  const chartType = useChartSetting(slot, 'chartType');
  const lineSource = useChartSetting(slot, 'lineSource');
  const scaleMode = useChartSetting(slot, 'scaleMode');
  const autoScale = useChartSetting(slot, 'autoScale');
  const adjusted = useChartSetting(slot, 'adjusted');
  const instances = useChartInstances(slot);
  // Range buttons act on the active chart.
  const rangeRequest = useChartStore((s) => (active ? s.rangeRequest : null));
  // A change this chart makes itself (a fallback symbol, the axis's auto-fit).
  const setChart = useCallback(
    (patch: Partial<ChartSettings>) => {
      if (useWorkspaceStore.getState().active !== slot) updateChart(slot, patch);
      else if (patch.symbol !== undefined) useChartStore.getState().setSymbol(patch.symbol);
      else if (patch.interval !== undefined) useChartStore.getState().setInterval(patch.interval);
      else useChartStore.setState(patch);
    },
    [slot],
  );
  const symbolList = useSymbols();
  const symbols = symbolList.data;
  const symbolsLoading = symbolList.isLoading;
  const transform = transformFor(chartType);
  // Minute charts follow the market; a replay shows a fixed past.
  const live = useReplayStore((s) => s.mode === 'off');
  const extendedSetting = useChartSetting(slot, 'extended');
  const extended = extendedHoursOn(
    extendedSetting,
    interval,
    symbols?.find((s) => s.symbol === symbol)?.hasExtendedHours === true,
  );
  const history = useBarHistory({ symbol, interval, adjusted, transform, extended }, live);
  // The bar under the crosshair: this chart's own, or another chart's at the same time (G9).
  const [hoverIndex, setHover] = useState<number | null>(null);
  const setHoverIndex = useChartDataStore((s) => s.setHoverIndex);
  useEffect(() => {
    if (active) setHoverIndex(hoverIndex);
  }, [active, hoverIndex, setHoverIndex]);
  const onHover = useCallback(
    (index: number | null) => {
      if (!ownsCrosshair(slot)) return;
      setHover(index);
      shareHover(slot, index);
    },
    [slot],
  );
  const [paneLayout, setPaneLayout] = useState<PaneLayout>({});
  // The chunks (CHUNK_S) of the first and last visible bar of a chart to the second: the spread
  // pane loads those (set only when the view crosses a chunk, not on every scroll frame).
  const [spreadSpan, setSpreadSpan] = useState<readonly [number, number] | null>(null);
  const onAutoScaleChange = useCallback(
    (on: boolean) => {
      setChart({ autoScale: on });
    },
    [setChart],
  );
  // The chart engine, for one-shot actions (jump to latest, reset view, snapshot).
  const engineRef = useRef<ChartEngine | null>(null);
  const backdropRef = useRef<HTMLDivElement>(null);
  // The navigator follows the engine's range itself, so a scroll does not render the whole area.
  const [engine, setEngine] = useState<ChartEngine | null>(null);
  // Drawings are edited on the active chart (a manager on its engine); the others show theirs.
  const attachDrawings = useDrawingManager();
  const activeRef = useRef(active);
  const drawingsRef = useRef<DrawingView>(NO_DRAWINGS);
  const gapZonesRef = useRef<readonly GapZone[]>([]);
  const forecastRef = useRef<ForecastView | null>(null);
  const compareRef = useRef<readonly CompareBars[]>([]);
  const signalMarksRef = useRef<readonly SignalMark[]>([]);
  const newsMarksRef = useRef<readonly NewsMark[]>([]);
  const eventMarksRef = useRef<readonly EventMark[]>([]);
  const costLinesRef = useRef<readonly CostLine[]>([]);
  const barsRef = useRef<readonly Bar[]>([]);
  const tradeBoxesRef = useRef<readonly TradeBox[]>([]);
  const equityMarksRef = useRef<EquityMarks | null>(null);
  const laneViewRef = useRef<LaneView | null>(null);
  const profileRef = useRef<VolumeProfileView>(NO_PROFILES);
  // The forecast candle under the pointer (its tooltip); a click on the fan opens the Forecast tab.
  const [forecastHover, setForecastHover] = useState<{
    h: number;
    x: number;
    y: number;
    left: boolean;
    up: boolean;
  } | null>(null);
  const forecastAt = useCallback((at: ChartPointer | null) => {
    const view = forecastRef.current;
    if (at === null || view === null) return null;
    const index = Math.round(at.logical);
    const bar = view.bars.find((b) => b.index === index);
    return bar === undefined ? null : { h: index - view.origin, bar };
  }, []);
  const unsubscribeForecast = useRef<() => void>(() => undefined);
  const onEngine = useCallback(
    (engine: ChartEngine | null) => {
      engineRef.current = engine;
      setEngine(engine);
      attachDrawings(activeRef.current ? engine : null);
      if (!activeRef.current) engine?.setDrawings(drawingsRef.current);
      engine?.setGaps(gapZonesRef.current);
      engine?.setForecast(forecastRef.current);
      engine?.setCompare(compareRef.current);
      engine?.setSignals(signalMarksRef.current);
      engine?.setNews(newsMarksRef.current);
      engine?.setEventMarks(eventMarksRef.current);
      engine?.setCostLines(costLinesRef.current);
      engine?.setTrades(tradeBoxesRef.current);
      engine?.setEquity(equityMarksRef.current);
      engine?.setLanes(laneViewRef.current);
      engine?.setVolumeProfile(profileRef.current);
      unsubscribeForecast.current();
      if (engine === null) return;
      const offPointer = engine.onPointer((at) => {
        const found = forecastAt(at);
        if (found === null || at === null) {
          setForecastHover(null);
          return;
        }
        // Near the right or bottom edge the tooltip opens left of or above the pointer.
        const { clientWidth, clientHeight } = engine.element();
        setForecastHover({
          h: found.h,
          x: at.x,
          y: at.y,
          left: at.x > clientWidth - TOOLTIP_ROOM.width,
          up: at.y > clientHeight - TOOLTIP_ROOM.height,
        });
      });
      const offClick = engine.onClick((at) => {
        // Not a click that draws, erases or picks a drawing.
        const drawing = useDrawingStore.getState();
        if (drawing.tool !== null || drawing.pointerTool !== null || drawing.hoverId !== null) {
          return;
        }
        const found = forecastAt(at);
        // Inside the 95% band of a forecast bar.
        if (found !== null && at.price >= found.bar.bands[0] && at.price <= found.bar.bands[5]) {
          useUiStore.getState().openSidebar('forecast');
          return;
        }
        // Under a news mark, or on any bar while the News tab shows: that bar's headlines (E9).
        const index = Math.round(at.logical);
        const bar = barsRef.current[index];
        const ui = useUiStore.getState();
        const { symbol: shown, interval: every } = useChartStore.getState();
        // Seconds bars have no headlines of their own.
        const reading = showsTab(ui, 'news') && !isSecondInterval(every);
        const marked = newsMarksRef.current.some((m) => m.index === index);
        if (bar !== undefined && (reading || (marked && at.price < bar.low))) {
          useNewsStore.getState().setPick({ symbol: shown, interval: every, time: bar.time });
          ui.openSidebar('news');
        }
      });
      const offMarker = engine.onMarkerClick(openMark);
      unsubscribeForecast.current = () => {
        offPointer();
        offClick();
        offMarker();
      };
    },
    [attachDrawings, forecastAt],
  );
  // Alt+R: back to the latest bars at the default zoom.
  useGlobalHotkey(
    (event) => active && altKey('KeyR')(event),
    () => {
      engineRef.current?.resetView();
    },
  );
  // The right-click point, and the bar under it (for "Forecast from this bar").
  const [menuAt, setMenuAt] = useState<{
    x: number;
    y: number;
    price: number | null;
    bar: Bar | null;
    index: number;
    alert: Alert | null;
  } | null>(null);
  const contextMenu = usePresence(menuAt);
  // Stable: ActionMenu re-subscribes its click-away listener when onClose changes.
  const closeContextMenu = useCallback(() => {
    setMenuAt(null);
  }, []);
  const [offLatest, setOffLatest] = useState(false);
  // Until the first indicator is ever added (uids are never reused, so seq counts additions).
  const firstRun = useIndicatorStore((s) => s.seq === 0) && active;
  const theme = useShownTheme();
  const timeZone = useDisplayTimeZone();
  // Terminal mode (ER6) draws the candles in its own amber: the colours picked wait until it is off.
  const terminal = useTerminal();
  const upColor = useSettingsStore((s) => (terminal ? null : s.upColor));
  const downColor = useSettingsStore((s) => (terminal ? null : s.downColor));
  const lastPriceLine = useSettingsStore((s) => s.lastPriceLine);
  const showVolume = useSettingsStore((s) => s.volume);
  const quietVolume = useSettingsStore((s) => s.quietVolume);
  const textScale = useSettingsStore((s) => s.textScale);
  const chartText = useSettingsStore((s) => s.chartText);
  const accent = useSettingsStore((s) => s.accent);
  // The chart's own background (ER5, kept in the layout), else Settings › Appearance's.
  const ownBackdrop = useChartSetting(slot, 'backdrop');
  const backdropKind = useSettingsStore((s) => ownBackdrop ?? s.backdrop);
  // The gain/loss pair and the font change the tokens the chart reads (DEF3).
  const pnl = useSettingsStore((s) => s.pnl);
  const font = useSettingsStore((s) => s.font);
  const showWatermark = useSettingsStore((s) => s.watermark);
  // Settings › Chart (DEF4): on every chart at once.
  const look = useSettingsStore((s) => s.chart);
  const legendFocus = useUiStore((s) => s.legendFocus);
  const emphasis = useUiStore((s) => s.emphasis);
  const setEmphasis = useUiStore((s) => s.setEmphasis);
  useEffect(() => {
    if (emphasis === null || !active) return;
    const timer = window.setTimeout(() => {
      setEmphasis(null);
    }, EMPHASIS_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, [emphasis, setEmphasis, active]);

  const data = history.data;
  const allBars = history.bars;
  // Bar starts on the UTC clock (a daily bar from its exchange's midnight), to line this chart's
  // bars up with the other charts' by time (G9).
  const zone = symbols?.find((s) => s.symbol === (data?.symbol ?? symbol))?.timezone;
  const allStarts = useMemo(() => {
    const last = allBars.at(-1);
    const at = last === undefined ? 0 : barSeconds(last.time);
    return barStarts(allBars, zone === undefined ? 0 : zoneOffsetSeconds(at, zone));
  }, [allBars, zone]);
  const barLength = intervalSeconds(data?.interval ?? interval);
  // Bar replay (R7): only the bars up to the cursor are shown. It runs on the active chart; the
  // others show the bars closed by the end of its cursor's bar (G9).
  const replay = useReplayStore();
  const replayOn =
    active && replay.mode === 'on' && replay.symbol === symbol && replay.cursor !== null;
  const cutoff = !active && replay.mode === 'on' ? replay.cutoff : null;
  const replaying = replayOn || cutoff !== null;
  const cursorIndex = useMemo(() => {
    if (!replayOn || replay.cursor === null) return -1;
    const at = barSeconds(replay.cursor);
    return allBars.findLastIndex((bar) => barSeconds(bar.time) <= at);
  }, [replayOn, replay.cursor, allBars]);
  const upTo = replayOn
    ? cursorIndex + 1
    : cutoff !== null
      ? closedBy(allStarts, barLength, cutoff)
      : allBars.length;
  const bars = useMemo(
    () => (upTo === allBars.length ? allBars : allBars.slice(0, upTo)),
    [allBars, upTo],
  );
  const starts = useMemo(
    () => (bars.length === allStarts.length ? allStarts : allStarts.slice(0, bars.length)),
    [allStarts, bars.length],
  );
  useEffect(() => {
    if (!active) return;
    // From all the bars: the cursor bar ends where the next one starts (a month bar is not 31
    // days). shortcut: a session's last intraday bar on a chart without extended hours ends one
    // bar after its start, up to a bar past the close; exact once intraday pages carry sessions.
    const end = replayOn && cursorIndex >= 0 ? barSpan(allStarts, cursorIndex, barLength)[1] : null;
    if (useReplayStore.getState().cutoff !== end) useReplayStore.setState({ cutoff: end });
  }, [active, replayOn, cursorIndex, allStarts, barLength]);
  // The crosshair and time span shared with the other charts (G9). The clock is the bars the
  // chart draws in this commit (set before ChartView's effects give them to the engine); a new data
  // set shares its view once it has taken the shared span (`adopted`), not its default one before.
  const viewKey = `${data?.symbol ?? symbol}|${data?.interval ?? interval}`;
  const clock = useRef({ starts, length: barLength, key: viewKey });
  useLayoutEffect(() => {
    clock.current = { starts, length: barLength, key: viewKey };
  });
  const adopted = useRef<string | null>(null);
  useEffect(
    () =>
      joinChartSync(slot, {
        clock: () => clock.current,
        follow: (index) => {
          engineRef.current?.setSyncedCrosshair(index);
          setHover(index);
        },
        show: (range) => {
          engineRef.current?.setVisibleRange(range);
        },
      }),
    [slot],
  );
  // Other bars (another symbol's, or older ones): the bar at the main window's crosshair again.
  useEffect(() => {
    remark(slot);
  }, [slot, starts, viewKey]);
  // Set before ChartView's effects too: the engine reports its range while it takes the bars, and a
  // replay that jumped back left "Scroll to the latest bar" on, read against the old count (WV1).
  const shownCount = useRef(bars.length);
  useLayoutEffect(() => {
    shownCount.current = bars.length;
    barsRef.current = bars;
  });
  const shownSymbol = data?.symbol ?? symbol;
  const shownInterval = data?.interval ?? interval;
  // Live trades move the last bar (A3); the legend shows it as drawn.
  const liveBar = useLiveBar(
    engineRef,
    bars.at(-1),
    {
      symbol: shownSymbol,
      interval: shownInterval,
      extended: data?.regularHours != null,
      enabled: live && !replayOn && transform === 'none',
    },
    history.refreshNewest,
  );
  const streamed = useLiveStore(
    (s) => s.status?.state === 'live' && s.status.streamed.includes(shownSymbol),
  );
  const info = symbols?.find((s) => s.symbol === shownSymbol);
  // A spread at or below zero (LP7) has no log, % or indexed scale: it is drawn on a normal one.
  const scaleLock = useMemo(
    () =>
      info !== undefined && isPair(info) && bars.some((b) => b.open <= 0 || b.close <= 0)
        ? `${info.display} has values at or below zero: the log, % and indexed scales need ` +
          'prices above zero'
        : null,
    [info, bars],
  );
  useEffect(() => {
    if (active) useUiStore.getState().setScaleLock(scaleLock);
  }, [active, scaleLock]);
  const unit = volumeUnit(info, shownInterval);
  const coin = info?.type === 'crypto';
  // A small chart of a grid has a one-line legend and no symbol watermark (UX11); one chart alone
  // keeps its full legend whatever its size (the user's decision).
  const [areaRef, smallBox] = useSmallChart();
  const phone = onPhone();
  const small = phone || (several && smallBox);
  const [linesOpen, setLinesOpen] = useState(false);
  // In a replay every chart says the past it shows, by its last bar, whatever the watermark
  // setting and size (ER5).
  const replayBar = replaying ? bars.at(-1) : undefined;
  const watermark =
    replayBar !== undefined
      ? `REPLAY · ${formatBarTime(replayBar.time, timeZone)}`
      : showWatermark && !small
        ? `${info?.display ?? shownSymbol} · ${shownInterval}`
        : null;
  const intraday = /[smh]$/.test(shownInterval);
  const display = useMemo(
    () => ({
      upColor,
      downColor,
      hollowUp: terminal,
      lastPriceLine,
      volume: showVolume || phone,
      quietVolume,
      fontSize: chartText ?? Math.round(12 * textScale),
      watermark,
      // Marked on the chart whatever the watermark setting: an invented series is no market.
      synthetic: isSynthetic(info),
      grid: look.grid,
      crosshair: look.crosshair,
      rightMargin: look.rightMargin,
      barsAtOpen: look.barsAtOpen,
      // The day by the exchange's clock (crypto's and a coin-led pair's by UTC), intraday only.
      sessionBreaks:
        look.sessionBreaks && intraday && info !== undefined
          ? neverCloses(info)
            ? 'UTC'
            : info.timezone
          : null,
      // Not in a replay: the last bar shown is in the past there.
      countdown: look.countdown && !replayOn ? shownInterval : null,
      market: info ?? null,
    }),
    [
      upColor,
      downColor,
      terminal,
      lastPriceLine,
      showVolume,
      phone,
      quietVolume,
      textScale,
      chartText,
      watermark,
      info,
      look,
      intraday,
      replayOn,
      shownInterval,
    ],
  );
  const selected = symbols?.find((s) => s.symbol === symbol);
  // A price's digits: the symbol's tick, or Settings › Numbers' fixed digits (DEF1); the chart is
  // memoised, so it reads the number settings itself to write its legends again on a change.
  useSettingsStore((s) => s.numbers);
  // Settings › Dates & time and Currency (DEF2): the legends again, and the chart's time labels.
  const dates = useSettingsStore((s) => s.dates);
  useSettingsStore((s) => s.currency);
  useSettingsStore((s) => s.privacy.hide_amounts); // the panes' legends (QW5)
  useEffect(() => {
    engineRef.current?.refreshTimeLabels();
  }, [dates]);
  const tick = info?.decimals ?? DEFAULT_DECIMALS;
  const decimals = priceDigits(tick);
  const hasVolume = info?.hasVolume ?? true;
  const name = selected?.display ?? symbol;

  // A symbol remembered from an older universe (renamed or removed) falls back to the default.
  useEffect(() => {
    if (symbols === undefined || symbols.length === 0) return;
    if (symbols.some((s) => s.symbol === symbol)) return;
    setChart({
      symbol: symbols.find((s) => s.symbol === DEFAULT_SYMBOL)?.symbol ?? symbols[0]?.symbol ?? '',
    });
  }, [symbols, symbol, setChart]);

  // A synthetic symbol (not a pair) has no minute bars: a minute interval moves to 1h. A symbol without
  // bars to the second moves from a second interval to 1m.
  useEffect(() => {
    if (
      selected !== undefined &&
      !hasMinuteBars(selected) &&
      MINUTE_INTERVALS.some((m) => m.interval === interval)
    ) {
      setChart({ interval: '1h' });
    } else if (selected !== undefined && !selected.hasSeconds && isSecondInterval(interval)) {
      setChart({ interval: hasMinuteBars(selected) ? '1m' : '1h' });
    }
  }, [selected, interval, setChart]);

  // Scrolling near the oldest loaded bar fetches the page before it. The handler must be stable
  // (ChartView re-creates the chart when it changes), so it reads the latest state from a ref.
  const latest = useRef(history);
  useEffect(() => {
    latest.current = history;
  });

  useChartSnapshot(
    engineRef,
    backdropRef,
    { bars, decimals, info, symbol: shownSymbol, interval: shownInterval },
    active,
  );
  const onVisibleRangeChange = useCallback(
    (range: LogicalRange | null) => {
      const h = latest.current;
      if (range !== null && range.from < LOAD_OLDER_THRESHOLD && h.hasOlder && !h.isLoadingOlder) {
        h.loadOlder();
      }
      setOffLatest(range !== null && range.to < shownCount.current - 1);
      const shown = h.bars;
      if (range !== null && h.data !== undefined && isSecondInterval(h.data.interval)) {
        const chunk = (i: number) => {
          const bar = shown[Math.min(Math.max(Math.round(i), 0), shown.length - 1)];
          return bar === undefined ? 0 : Math.floor(barSeconds(bar.time) / CHUNK_S) * CHUNK_S;
        };
        const [from, to] = [chunk(range.from), chunk(range.to)];
        setSpreadSpan((span) => (span?.[0] === from && span[1] === to ? span : [from, to]));
      }
      if (adopted.current === clock.current.key) shareRange(slot, range);
      scheduleSave();
    },
    [slot],
  );

  // The layout reads the pane sizes and the visible bars from the chart when it saves.
  useEffect(() => {
    const capture = () => {
      const engine = engineRef.current;
      const range = engine?.visibleLogicalRange() ?? null;
      return {
        stretches: engine?.paneStretches() ?? {},
        visibleRange: range === null ? null : saveRange(latest.current.bars, range),
      };
    };
    registerViewCapture(slot, capture);
    // A template applied (LP6) sizes the panes of its indicators, now or when they are created.
    registerStretcher(slot, (stretches) => {
      engineRef.current?.setPaneStretches(stretches);
    });
    return () => {
      registerViewCapture(slot, null);
      registerStretcher(slot, null);
      // Hidden by the grid (G9): this view comes back with it, and is saved meanwhile. Not when
      // another layout took this place (its own view is pending) or left it empty.
      const data = latest.current.data;
      const workspace = useWorkspaceStore.getState();
      const kept = workspace.charts[slot]?.chart;
      if (
        data === undefined ||
        slot < shownCharts(workspace) ||
        useLayoutStore.getState().pending[slot] !== undefined ||
        kept?.symbol !== data.symbol ||
        kept.interval !== data.interval
      ) {
        return;
      }
      const view = { symbol: data.symbol, interval: data.interval, ...capture() };
      useLayoutStore.setState((s) => ({ pending: { ...s.pending, [slot]: view } }));
    };
  }, [slot]);

  // Range buttons: once bars of the range's interval are in, load older pages until the range's
  // start is covered (or history ends), then show it. The focus is derived from the loaded bars;
  // ChartView applies each request `seq` once, so later paging does not move the view again.
  const times = useMemo(() => bars.map((bar) => barSeconds(bar.time)), [bars]);
  const rangeTarget = useMemo(() => {
    if (rangeRequest === null || history.isLoading || data === undefined) return null;
    if (data.symbol !== symbol || data.interval !== RANGE_INTERVAL[rangeRequest.id]) return null;
    // 1D and 5D count sessions on the exchange's clock: wait for it (a view is applied once).
    if (symbolsLoading) return null;
    const start = rangeStart(rangeRequest.id, times, info);
    return { start, covered: (times[0] ?? 0) <= start || !history.hasOlder };
  }, [
    rangeRequest,
    history.isLoading,
    history.hasOlder,
    data,
    symbol,
    times,
    info,
    symbolsLoading,
  ]);
  useEffect(() => {
    const h = latest.current;
    // Again only when bars came in: a page that failed is not asked for without end (WV9).
    if (rangeTarget !== null && !rangeTarget.covered && !h.isLoadingOlder) h.loadOlder();
  }, [rangeTarget]);
  const focus = useMemo<FocusRequest | null>(
    () =>
      rangeRequest !== null && rangeTarget?.covered === true
        ? {
            range: logicalRangeFrom(times, rangeTarget.start, look.rightMargin),
            seq: rangeRequest.seq,
          }
        : null,
    [rangeRequest, rangeTarget, times, look.rightMargin],
  );

  // Indicators are computed over exactly the loaded bars. While another data set loads, the
  // previous values stay on the previous bars (series = null pauses the queries).
  const series = useMemo(
    () =>
      history.isLoading || data === undefined
        ? null
        : {
            symbol: data.symbol,
            interval: data.interval,
            adjusted: data.adjusted,
            transform,
            extended: data.regularHours !== null,
          },
    [history.isLoading, data, transform],
  );
  // Computed over all the loaded bars (a replay step does not ask the backend again) and shown up
  // to the cursor: every indicator's value at bar k uses only bars <= k (tested for each one).
  const indicators = useChartIndicators(series, allBars, instances, bars.length);
  // Not while a Regime on the chart draws its own tint (one tint, not two); a hidden one, or one
  // whose interval the chart cannot show, leaves the background's.
  const regimeBackdrop =
    backdropKind === 'regime' &&
    !indicators.views.some(
      (v) =>
        v.instance.id === 'regime' &&
        v.instance.visible &&
        v.outputs.some((o) => o.shown && o.values.length > 0),
    );
  const regime = useChartIndicators(
    series,
    allBars,
    regimeBackdrop ? REGIME_BACKDROP : NO_INSTANCES,
    bars.length,
  );

  // A layout just opened: once its bars are in, restore its pane sizes and visible bars.
  const pendingView = useLayoutStore((s) => s.pending[slot]);
  useEffect(() => {
    const engine = engineRef.current;
    if (pendingView === undefined || engine === null || data === undefined || history.isLoading) {
      return;
    }
    if (data.symbol !== symbol || data.interval !== interval) return;
    engine.setPaneStretches(pendingView.stretches);
    // The chart moved on (another symbol or interval, a fallback; from a page too, before the chart
    // was ever mounted, DH2): the heights are its indicators', the bars are no longer the ones.
    const range = pendingRange(pendingView, { symbol, interval });
    if (range !== null && times.length > 0) {
      // With Time sync the active chart leads: bars that came since move each market's by its own.
      const shown = (active ? null : sharedRange(slot)) ?? restoreRange(times, range, look);
      engine.setVisibleRange(shown);
      shareRange(slot, shown);
    }
    clearPending(slot);
  }, [pendingView, data, symbol, interval, history.isLoading, times, slot, look, active]);

  // Gap zones of the loaded bars (Structure menu), shared with the Gaps panel.
  const structure = useStructureStore();
  const allGaps = useGaps(series, {
    enabled: structure.gaps,
    minPct: structure.gapMinPct,
    partial: structure.gapPartial,
  });
  const barIndex = useMemo(() => new Map(bars.map((bar, i) => [bar.time, i])), [bars]);
  // In a replay a gap after the cursor is unknown, and one filled after it is still open.
  const gaps = useMemo(
    () =>
      allGaps.flatMap((g) =>
        !barIndex.has(g.time)
          ? []
          : [
              // In a replay the deepest fill so far is unknown (the backend's is over all bars).
              !replaying
                ? g
                : g.filledTime !== null && barIndex.has(g.filledTime)
                  ? g
                  : { ...g, filledTime: null, fillPrice: null },
            ],
      ),
    [allGaps, barIndex, replaying],
  );
  useEffect(() => {
    gapZonesRef.current = gaps.map((g) => ({
      start: barIndex.get(g.time) ?? 0,
      end: g.filledTime === null ? null : (barIndex.get(g.filledTime) ?? null),
      top: g.top,
      bottom: g.bottom,
      direction: g.direction,
    }));
    engineRef.current?.setGaps(gapZonesRef.current);
  }, [gaps, barIndex]);

  // The bars shown are the ones asked for (not the previous symbol's, kept while loading).
  const sameSeries = data?.symbol === symbol && data.interval === interval;
  const ownBars = !history.isLoading && sameSeries;

  // Drawings: the active chart's manager, or this symbol's drawings read-only.
  const readOnly = useSymbolDrawings(symbol, !active);
  const hideAll = useDrawingStore((s) => s.hideAll);
  useEffect(() => {
    if (activeRef.current !== active) {
      activeRef.current = active;
      attachDrawings(active ? engineRef.current : null);
    }
    drawingsRef.current = { ...NO_DRAWINGS, drawings: sameSeries ? readOnly : [], hideAll };
    if (!active) engineRef.current?.setDrawings(drawingsRef.current);
  }, [active, attachDrawings, readOnly, hideAll, sameSeries]);

  // Volume profiles (SA1, the Structure menu and the Volume profile drawings).
  const ownDrawings = useDrawingStore((s) => s.drawings);
  const shownDrawings = active ? ownDrawings : readOnly;
  const profile = useSettingsStore((s) => s.chart.profile);
  useEffect(() => {
    profileRef.current = {
      visible: structure.profileVisible,
      rows: profile.rows,
      valueArea: profile.valueAreaPct / 100,
      width: profile.widthPct / 100,
      // Each day by the exchange's clock, as the session breaks.
      sessions:
        structure.profileSessions && intraday && info !== undefined
          ? neverCloses(info)
            ? 'UTC'
            : info.timezone
          : null,
      fixed:
        hideAll || !sameSeries
          ? []
          : shownDrawings.flatMap((d) => {
              const [a, b] = d.points;
              return d.type === 'volume_profile' && !d.hidden && a && b
                ? [
                    {
                      from: a.time,
                      to: b.time,
                      rows: d.props.rows ?? PROFILE_ROWS,
                      valueArea: (d.props.value_area_pct ?? VALUE_AREA * 100) / 100,
                    },
                  ]
                : [];
            }),
    };
    engineRef.current?.setVolumeProfile(profileRef.current);
  }, [
    structure.profileVisible,
    structure.profileSessions,
    profile,
    intraday,
    info,
    hideAll,
    sameSeries,
    shownDrawings,
  ]);

  // A new data set (another symbol or interval, a chart just shown) takes the time span the
  // charts share, unless a saved layout or a range button sets its view.
  useEffect(() => {
    if (!ownBars || bars.length === 0 || adopted.current === viewKey) return;
    adopted.current = viewKey;
    const range = pendingView === undefined && rangeRequest === null ? sharedRange(slot) : null;
    if (range !== null) engineRef.current?.setVisibleRange(range);
  }, [ownBars, bars.length, viewKey, pendingView, rangeRequest, slot]);
  // Time sync turned on, or more charts shown: the others take the active chart's span.
  const timeSync = useWorkspaceStore((s) => s.sync.time);
  useEffect(() => {
    if (active && timeSync && several) {
      shareRange(slot, engineRef.current?.visibleLogicalRange() ?? null);
    }
  }, [active, timeSync, several, slot]);

  // The Strategy tab's signals (P4 B0): computed over the whole history, so in a replay only those
  // up to the cursor have a bar here (a signal never depends on later bars). Hidden while the user
  // practises (B6): the strategy shows only once the practice ends. They are of the chart's
  // symbol: never drawn on the previous symbol's bars, kept while the next ones load.
  const signals = useChartSignals().result.data;
  const practising = usePracticeStore((s) => s.session !== null);
  const practice = usePractice(usePracticeQuery()).data; // null query: no practice
  useEffect(() => {
    signalMarksRef.current =
      signals === undefined || practising || !sameSeries || !active
        ? []
        : SIGNAL_KINDS.flatMap((kind) =>
            signals.times[kind].flatMap((time) => {
              const index = barIndex.get(time);
              return index === undefined ? [] : [{ index, kind }];
            }),
          );
    engineRef.current?.setSignals(signalMarksRef.current);
  }, [signals, barIndex, practising, sameSeries, active]);

  // The unusual news bars (E9) while their marks are on, on the chart's own bars (in a replay those
  // up to the cursor: a bar's count never depends on later bars).
  const newsOn =
    useSettingsStore((s) => s.news.marks) &&
    info !== undefined &&
    hasNews(info) &&
    !isSecondInterval(interval);
  const news = useNews(newsOn ? { symbol, interval, origin: null, at: null, extended } : null).data;
  useEffect(() => {
    newsMarksRef.current =
      !newsOn || news === undefined || !sameSeries
        ? []
        : news.unusual.flatMap((m) => {
            const index = barIndex.get(m.time);
            return index === undefined ? [] : [{ index, count: m.count }];
          });
    engineRef.current?.setNews(newsMarksRef.current);
  }, [newsOn, news, barIndex, sameSeries]);

  // The calendar's events and your trades as markers (LP2), each on the bar that holds its time.
  const hiddenMarks = useChartDataStore((s) => s.hiddenMarks);
  const chartMarks = useChartMarks({
    symbol,
    interval,
    bars,
    adjusted,
    zone: zone ?? DEFAULT_EXCHANGE_ZONE,
    hidden: hiddenMarks,
    enabled: info !== undefined && !isSynthetic(info),
  });
  useEffect(() => {
    eventMarksRef.current = sameSeries && !history.isLoading ? chartMarks.marks : [];
    engineRef.current?.setEventMarks(eventMarksRef.current);
  }, [chartMarks.marks, sameSeries, history.isLoading]);
  useEffect(() => {
    costLinesRef.current = sameSeries && !history.isLoading ? chartMarks.costs : [];
    engineRef.current?.setCostLines(costLinesRef.current);
  }, [chartMarks.costs, sameSeries, history.isLoading]);
  // The symbol's own bars up to now: not the last symbol's while its own load, not a replay's.
  const ownLive = ownBars && !replaying;
  const alertAt = useAlertLines(engine, symbol, ownLive);

  // The last backtest's trades (B2), on its own symbol and bars only; in a replay a trade still
  // open at the cursor shows up to it (B6). While practising, the user's own trades instead.
  const run = useStrategyStore((s) => s.run);
  const showTrades = useStrategyStore((s) => s.showTrades);
  const agentTrades = useStrategyStore((s) => s.agentTrades);
  const tabStrategy = useStrategyStore((s) => s.current?.strategy);
  const backtest = useRunResult(run).data;
  useEffect(() => {
    const own =
      active &&
      showTrades &&
      ownBars &&
      run?.query.strategy === tabStrategy && // the tab's strategy, as the tab shows its result
      backtest !== undefined &&
      backtest.symbol === symbol &&
      backtest.interval === interval;
    const mine =
      active &&
      ownBars &&
      practice !== undefined &&
      practice.symbol === symbol &&
      practice.interval === interval;
    // A paper agent's trades (AG1b) when they are on the chart's symbol and bars.
    const agent =
      active &&
      showTrades &&
      ownBars &&
      agentTrades !== null &&
      agentTrades.symbol === symbol &&
      agentTrades.interval === interval;
    const trades = practising
      ? mine
        ? practice.trades
        : []
      : agent
        ? agentTrades.trades
        : own
          ? backtest.trades
          : [];
    const last = bars.at(-1);
    tradeBoxesRef.current = trades.flatMap((t) => {
      const entry = barIndex.get(t.entry_time);
      if (entry === undefined) return [];
      const side = t.side === 'short' ? 'short' : 'long';
      const exit = barIndex.get(t.exit_time);
      if (exit !== undefined) {
        return [
          { entry, exit, entryPrice: t.entry_price, exitPrice: t.exit_price, side, ret: t.ret },
        ];
      }
      if (!replayOn || last === undefined) return []; // beyond the bars loaded
      // Still open at the replay's bar: marked at its close.
      const ret = (side === 'short' ? -1 : 1) * (last.close / t.entry_price - 1);
      return [
        {
          entry,
          exit: bars.length - 1,
          entryPrice: t.entry_price,
          exitPrice: last.close,
          side,
          ret,
        },
      ];
    });
    engineRef.current?.setTrades(tradeBoxesRef.current);
  }, [
    backtest,
    showTrades,
    agentTrades,
    run,
    tabStrategy,
    ownBars,
    symbol,
    interval,
    barIndex,
    bars,
    replayOn,
    practising,
    practice,
    active,
  ]);

  // The forecast (Structure menu), one query shared with the Forecast tab; drawn from its origin
  // bar (the last one, the frozen replay origin or a past bar), so a stale symbol's forecast is
  // not drawn; the actual closes shown after it get a dot in their band's colour.
  const forecast = useChartForecast(structure.forecast && active);
  useEffect(() => {
    const f = structure.forecast && ownBars && active ? forecast.data : undefined;
    const origin = f === undefined ? undefined : barIndex.get(f.lastTime);
    forecastRef.current =
      f === undefined || origin === undefined
        ? null
        : forecastView(f, origin, transform === 'none' ? bars : []); // Heikin Ashi: no real closes
    engineRef.current?.setForecast(forecastRef.current);
  }, [structure.forecast, forecast.data, barIndex, bars, transform, ownBars, active]);

  // Compare: the other symbols' bars, drawn as lines on the chart's own bar times.
  const compareSymbols = useChartSetting(slot, 'compare');
  // A synthetic symbol has no minute bars: on a minute chart it is listed, not requested.
  // On a second chart only symbols with seconds are requested (each loads a session of trades).
  const fetched = useMemo(
    () =>
      isSecondInterval(shownInterval)
        ? compareSymbols.filter((c) => symbols?.find((x) => x.symbol === c)?.hasSeconds === true)
        : MINUTE_INTERVALS.some((m) => m.interval === shownInterval)
          ? compareSymbols.filter((c) => hasMinuteBars(symbols?.find((x) => x.symbol === c)))
          : compareSymbols,
    [compareSymbols, symbols, shownInterval],
  );
  const compareData = useCompareBars(fetched, shownInterval, adjusted);
  const compared = useMemo(
    () =>
      compareSymbols.flatMap((symbol) => {
        const other = symbols?.find((x) => x.symbol === symbol);
        const index = fetched.indexOf(symbol);
        // Listed (and removable) while loading or when its bars never come: no line then.
        return [
          {
            symbol,
            display: other?.display ?? symbol,
            bars: compareData[index]?.bars ?? [],
            decimals: priceDigits(other?.decimals ?? DEFAULT_DECIMALS),
            synthetic: isSynthetic(other),
            note: index < 0 ? 'no minute bars' : null,
          },
        ];
      }),
    [compareSymbols, symbols, compareData, fetched],
  );
  useEffect(() => {
    const drawn = compared.filter((c) => c.bars.length > 0);
    compareRef.current = drawn;
    engineRef.current?.setCompare(drawn);
  }, [compared]);

  // A past-bar forecast ends with another symbol or interval, a replay, or the forecast off.
  const setForecastOrigin = useForecastOriginStore((s) => s.setOrigin);
  useEffect(() => {
    if (active) setForecastOrigin(null);
  }, [symbol, interval, setForecastOrigin, active]);
  useEffect(() => {
    if (replay.mode !== 'off' || !structure.forecast) setForecastOrigin(null);
  }, [replay.mode, structure.forecast, setForecastOrigin]);

  // Earlier periods over the chart (WV2), from its own bars.
  const lineField = drawsLine(chartType) ? lineSource : 'close';
  const periods = usePeriods(
    engine,
    slot,
    bars,
    lineField,
    barLength,
    zone ?? DEFAULT_EXCHANGE_ZONE,
    ownBars ? history : null,
    theme,
  );

  // The cursors A and B (WV2), on the bars shown: a replay's never past its bar.
  const cursors = useCursors(engine, bars, barLength, zone ?? DEFAULT_EXCHANGE_ZONE);

  // What the side panels (Data window, Gaps) show.
  const setChartData = useChartDataStore((s) => s.setData);
  useEffect(() => {
    if (active) {
      setChartData({
        bars,
        decimals,
        hasVolume,
        volumeUnit: unit,
        views: indicators.views,
        gaps,
        series,
        zone: zone ?? DEFAULT_EXCHANGE_ZONE,
        cursors,
        visible: () => engine?.visibleLogicalRange() ?? null,
      });
    }
  }, [
    setChartData,
    bars,
    decimals,
    hasVolume,
    unit,
    indicators.views,
    gaps,
    series,
    zone,
    cursors,
    engine,
    active,
  ]);
  // A gap picked in the Gaps panel, a trade in the results: scroll the chart to it, once the bars
  // of the chart's symbol are here (a trade of another symbol switches the chart first). One older
  // than them loads older pages until it is in, or until one fails; a bar not found
  // otherwise drops the request (each request scrolls once, or never). It is the active chart's:
  // another one does not carry it out when it becomes active (WV9).
  const focusBar = useChartDataStore((s) => s.focus);
  const focused = useRef(0);
  const askedFrom = useRef('');
  useEffect(() => {
    if (focusBar === null || focusBar.seq === focused.current) return;
    if (!active) focused.current = focusBar.seq;
    if (!ownBars || !active) return;
    const day = focusBar.day === true ? String(focusBar.time) : null;
    // A day (the calendar): its first intraday bar; on daily and longer bars the one that holds it
    // (a week's or month's starts before it); the last bar when the day is past them.
    const intraday = isIntraday(interval);
    const onDay =
      day === null
        ? -1
        : intraday
          ? bars.findIndex((b) => localDate(b.time, timeZone) >= day)
          : bars.findLastIndex((b) => String(b.time) <= day);
    const index =
      day === null
        ? barIndex.get(focusBar.time)
        : onDay >= 0
          ? onDay
          : intraday
            ? bars.length - 1
            : 0;
    const h = latest.current;
    const first = bars[0];
    const older =
      day === null
        ? barSeconds(focusBar.time) < (times[0] ?? -Infinity)
        : first !== undefined && day < localDate(first.time, timeZone);
    if ((index === undefined || day !== null) && older && h.hasOlder) {
      if (h.isLoadingOlder) return;
      const from = `${String(focusBar.seq)} ${String(times[0])}`;
      if (askedFrom.current !== from || !history.olderFailed) {
        askedFrom.current = from;
        h.loadOlder();
        return;
      }
    }
    focused.current = focusBar.seq;
    if (index !== undefined && index >= 0) engineRef.current?.showBar(index);
  }, [
    focusBar,
    barIndex,
    bars,
    times,
    timeZone,
    interval,
    ownBars,
    history.isLoadingOlder,
    history.olderFailed,
    active,
  ]);
  // Find (WV1): the bars its condition became true on, up to the replay's.
  const find = useFind(active);
  useEffect(() => {
    engine?.setFound(
      find.times.flatMap((t) => barIndex.get(t) ?? []),
      barIndex.get(find.times[find.at] ?? -1),
    );
    // The colours are the theme's when they are set.
  }, [engine, find.times, find.at, barIndex, theme]);
  const shownLines = useMemo(
    () => [
      ...presentLines(indicators.lines, active ? legendFocus : null, active ? emphasis : null),
      ...regime.lines,
    ],
    [indicators.lines, regime.lines, legendFocus, emphasis, active],
  );

  // The spread pane (SPR, A2b): bars to the second of a symbol with SIP quotes, in a pane of its
  // own, the visible chunks loaded newest first.
  const spreadOn =
    useChartSetting(slot, 'spread') && isSecondInterval(shownInterval) && info?.hasSeconds === true;
  const spreadChunks = useMemo(() => {
    if (!spreadOn || spreadSpan === null) return [];
    const [from, to] = spreadSpan;
    return chunksOf(
      bars.map((bar) => barSeconds(bar.time)).filter((t) => t >= from && t < to + CHUNK_S),
    );
  }, [spreadOn, spreadSpan, bars]);
  const spread = useSpread(shownSymbol, shownInterval, spreadChunks, spreadOn);
  // The pane on samples the symbol's spread by time of day in the background (Data quality).
  useRequestSpreadProfile(shownSymbol, spreadOn);
  // The spread of each bar, by its time (a 5s to 30s bar already starts its block of the grid).
  const spreadBars = useMemo(
    () => (spreadOn ? bars.map((bar) => spread.byTime.get(barSeconds(bar.time))) : []),
    [spreadOn, bars, spread.byTime],
  );
  // The Equity compare panel (ES3a): its marks over the bars and its gain pane.
  const equity = useEquityCompareChart(slot, active, bars, engineRef);
  useAnchorPick(active, bars, engineRef);
  // The Logic analyzer (LK9): a rule's lanes in their own pane.
  const lanes = useLogicLanes(active, series, allBars, bars, indicators.views, live, engineRef);
  useEffect(() => {
    equityMarksRef.current = equity.marks;
    laneViewRef.current = lanes.view;
  });
  const lines = useMemo((): readonly IndicatorLine[] => {
    const extra = [...equity.lines, ...lanes.lines];
    if (spreadOn) {
      extra.push({
        key: 'spread:cents',
        group: 'spread',
        output: 'cents',
        ownPane: true,
        plot: 'line',
        values: spreadBars.map((bar) => bar?.cents ?? null),
        color: SPREAD_COLOR,
        lineWidth: 1,
        visible: true,
        style: {},
        displayShift: 0,
        levels: [],
        levelFill: null,
      });
    }
    return extra.length === 0 ? shownLines : [...shownLines, ...extra];
  }, [spreadOn, shownLines, spreadBars, equity.lines, lanes.lines]);
  // Oscillators get their own pane and a legend at its top; the rest are listed over the price.
  const priceViews = indicators.views.filter((view) => view.spec?.overlay !== false);
  // A small chart folds the lines over the price into one button (UX11).
  const folded = [
    priceViews.length > 0 ? plural(priceViews.length, 'indicator') : '',
    compared.length > 0 ? `${format(compared.length, 'count')} compared` : '',
    periods.length > 0 ? plural(periods.length, 'period') : '',
  ]
    .filter(Boolean)
    .join(', ');
  const paneViews = indicators.views.filter((view) => view.spec?.overlay === false);

  // Replay: another symbol ends it; picking marks the bar under the pointer, a click starts there.
  useEffect(() => {
    if (active && replay.mode !== 'off' && replay.symbol !== symbol) replay.exit();
  }, [replay, symbol, active]);
  const picking = active && replay.mode === 'picking';
  useEffect(() => {
    engineRef.current?.setReplayPick(picking ? hoverIndex : null);
  }, [picking, hoverIndex]);
  useEffect(() => {
    const engine = engineRef.current;
    if (!picking || engine === null) return;
    const element = engine.element();
    const onPick = (event: PointerEvent) => {
      // The bar under the click itself (a tap has no hover before it).
      const index = engine.barIndexAtClientX(event.clientX);
      const bar = index === null ? undefined : allBars[index];
      if (event.button !== 0 || bar === undefined) return;
      useReplayStore.getState().setCursor(bar.time, true);
    };
    element.addEventListener('pointerdown', onPick, true);
    return () => {
      element.removeEventListener('pointerdown', onPick, true);
    };
  }, [picking, allBars]);
  // A replay started at a date (a learn page's exercise): its last bar on or before that day, once
  // this symbol's bars are in. A day before the loaded history leaves the pick to the user.
  const startDay = picking && replay.symbol === symbol ? replay.startDay : null;
  const loaded = !history.isLoading && data?.symbol === symbol && data.interval === interval;
  // What a page's dialog or command waits for (DH2): the bars, published above, and the
  // indicators on them (the CSV has both).
  const computing = indicators.views.some((v) => v.instance.visible && v.isFetching);
  const settled = active && ((loaded && !computing) || history.isError);
  useEffect(() => {
    if (settled) useChartLoad.setState({ ready: true });
  }, [settled]);
  useEffect(() => {
    if (startDay === null || !loaded) return;
    const bar = allBars.findLast((b) => localDate(b.time, timeZone) <= startDay);
    if (bar === undefined) {
      useReplayStore.setState({ startDay: null });
      // E.g. an hourly exercise older than the ~730 days of 1h bars the data source keeps.
      useUiStore
        .getState()
        .showToast(
          `No bars on or before ${datesIn(startDay)} here: pick a start bar on the chart.`,
        );
    } else useReplayStore.getState().setCursor(bar.time, true);
  }, [startDay, loaded, allBars, timeZone]);
  // Keep the cursor in view while replaying (unless the user scrolled back); a new start bar
  // always comes into view.
  const jumps = useRef(replay.jumps);
  useEffect(() => {
    if (!replayOn) return;
    const jumped = jumps.current !== replay.jumps;
    jumps.current = replay.jumps;
    if (jumped || !offLatest) engineRef.current?.scrollToLatest(!jumped);
    // The cursor moved: offLatest is read, not followed.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [replayOn, cursorIndex, replay.jumps]);
  // Leaving the replay: back to the present.
  const wasReplaying = useRef(false);
  useEffect(() => {
    if (wasReplaying.current && !replaying) engineRef.current?.scrollToLatest(false);
    wasReplaying.current = replaying;
  }, [replaying]);
  const step = useCallback(() => {
    const next = allBars[cursorIndex + 1];
    if (next === undefined) {
      useReplayStore.getState().setPlaying(false);
      useUiStore.getState().showToast('The replay reached the latest bar');
      return;
    }
    useReplayStore.getState().setCursor(next.time);
  }, [allBars, cursorIndex]);
  // Play stops on the bar Find's condition becomes true on (WV1): the bar stepped to, not the one
  // it stands on, or it would never leave it. While the answer is on its way Play waits.
  const pausing = useFindStore((s) => s.open && s.pauses);
  const waits = pausing && find.waiting;
  const problem = pausing ? (find.problem ?? find.mistake) : null;
  const stopAt = pausing ? find.next : undefined;
  const { key: findKey } = find;
  const play = useCallback(() => {
    step();
    const bar = allBars[cursorIndex + 1];
    if (stopAt === undefined || bar === undefined || barSeconds(bar.time) < barSeconds(stopAt))
      return;
    useReplayStore.getState().runTo(bar.time); // brought into view, though scrolled back from it
    useFindStore.getState().setFound(findKey, stopAt);
    useUiStore.getState().showToast('Paused: the condition became true');
  }, [step, allBars, cursorIndex, stopAt, findKey]);
  useEffect(() => {
    if (!replayOn || !replay.playing || waits) return;
    if (problem !== null) {
      useReplayStore.getState().setPlaying(false);
      useUiStore.getState().showToast(`Paused, nothing to stop at: ${problem}`);
      return;
    }
    const timer = window.setTimeout(play, 1000 / replay.speed);
    return () => {
      window.clearTimeout(timer);
    };
  }, [replayOn, replay.playing, replay.speed, play, waits, problem]);
  useGlobalHotkey((event) => replayOn && stepsReplay(event), step);

  const showProgress = useDelayedFlag(
    history.isLoading || history.isLoadingOlder,
    PROGRESS_DELAY_MS,
  );
  const showSkeleton = useDelayedFlag(history.isLoading && bars.length === 0, SKELETON_DELAY_MS);

  let status: string | undefined;
  if (history.isLoading) {
    status = `Loading ${name}…`;
  } else if (data?.stale) {
    // A copy's placeholder says so (the technical reason after " (" stays in the API's warnings).
    const placeholder = isSynthetic(info)
      ? data.warnings.find((w) => w.startsWith(PLACEHOLDER_PREFIX))
      : undefined;
    status = placeholder?.split(' (')[0] ?? 'Cached data (refresh failed)';
  }

  const backdrop = useMemo(
    () => (
      <ChartBackdrop
        ref={backdropRef}
        kind={backdropKind}
        bars={bars}
        symbol={shownSymbol}
        adjusted={adjusted}
        zone={timeZone}
        engine={active ? engine : null}
      />
    ),
    [backdropKind, bars, shownSymbol, adjusted, timeZone, active, engine],
  );

  return (
    // A click or focus in a chart makes it the active one; the pointer over it leads the
    // crosshair, a wheel or a drag on it the time span (G9).
    <div
      ref={areaRef}
      className={[
        styles.area,
        several && active ? styles.active : '',
        look.navigator && !small ? styles.withNavigator : '',
      ].join(' ')}
      role={several ? 'group' : undefined}
      aria-label={
        several
          ? `Chart ${String(slot + 1)}: ${name} ${interval}${active ? ' (active)' : ''}`
          : undefined
      }
      aria-busy={history.isLoading}
      onPointerDownCapture={() => {
        activateChart(slot);
      }}
      onFocusCapture={() => {
        activateChart(slot);
      }}
      onPointerEnter={() => {
        setPointerChart(slot);
      }}
      onPointerMoveCapture={(event) => {
        if (event.buttons !== 0) moveChart(slot);
      }}
      onWheelCapture={() => {
        moveChart(slot);
      }}
      onPointerLeave={() => {
        setPointerChart(null);
      }}
    >
      {showProgress && (
        <div
          className={styles.progress}
          role="progressbar"
          aria-label={history.isLoadingOlder ? 'Loading older bars' : `Loading ${name}`}
        />
      )}
      <LegendOHLC
        compact={small ? (hoverIndex === null ? 'close' : 'bar') : null}
        show={look.legend}
        name={info?.name}
        title={small ? (info?.display ?? shownSymbol) : (info?.name ?? shownSymbol)}
        about={info ? symbolLine(info) : null}
        note={info && <SymbolNoteLine symbol={info.symbol} />}
        interval={shownInterval}
        exchange={info?.exchange ?? ''}
        values={legendValues(bars, hoverIndex, liveBar)}
        decimals={decimals}
        hasVolume={hasVolume}
        volumeUnit={unit}
        status={status}
        badge={
          info &&
          (isSynthetic(info) ? (
            <>
              <SyntheticBadge />
              {isPair(info) && !small && (
                <span
                  className={styles.pairNote}
                  title="A pair has no true range inside a bar (the legs' highs need not come at the same moment): its high and low span only the open and the close, so it is drawn as a line"
                >
                  Pair: drawn as a line
                </span>
              )}
              {!small && (
                <IconButton
                  className={styles.legendAction}
                  label={`Edit ${info.display}`}
                  icon={<Pencil size={12} />}
                  onClick={() => {
                    useUiStore.getState().openModal('synthetic', info.symbol);
                  }}
                />
              )}
            </>
          ) : (
            <>
              <MarketStatus info={info} compact />
              <HaltBadge symbol={info.symbol} full={!small} />
              {!small && (
                <>
                  <EquityBadge symbol={info.symbol} />
                  <CorporateActionsBadge symbol={info.symbol} className={styles.legendAction} />
                  <NextEventChip event={chartMarks.next} today={chartMarks.today} />
                  {hasNews(info) && !isSecondInterval(shownInterval) && (
                    <NewsToggle className={styles.legendAction} />
                  )}
                </>
              )}
            </>
          ))
        }
        flashKey={
          // Not while another data set loads (the old bars are still shown): no false flash.
          hoverIndex === null && !history.isLoading
            ? `${shownSymbol}|${shownInterval}|${String(adjusted)}|${chartType}`
            : null
        }
      >
        {small && !phone && folded !== '' && (
          <button
            type="button"
            className={`${styles.hintLink} ${styles.fold}`}
            aria-expanded={linesOpen}
            onClick={() => {
              setLinesOpen(!linesOpen);
            }}
          >
            {linesOpen ? (
              <ChevronDown size={14} aria-hidden="true" />
            ) : (
              <ChevronRight size={14} aria-hidden="true" />
            )}
            {folded}
          </button>
        )}
        {(!small || phone || linesOpen) && (
          <>
            <CompareLegend
              compare={compared}
              time={bars[hoverIndex ?? bars.length - 1]?.time}
              field={lineField}
            />
            <PeriodLegend
              slot={slot}
              periods={periods}
              bars={bars}
              index={hoverIndex ?? bars.length - 1}
              field={lineField}
              zone={zone ?? DEFAULT_EXCHANGE_ZONE}
              timeZone={timeZone}
            />
            <IndicatorLegend
              views={priceViews}
              hoverIndex={hoverIndex}
              barCount={bars.length}
              decimals={decimals}
            />
          </>
        )}
        {!small && data !== undefined && isIntraday(data.interval) && !isSynthetic(info) && (
          <p
            className={styles.hint}
            title={
              data.source === 'alpaca'
                ? coin
                  ? "Alpaca's crypto bars, back to 2021: older ones download as you scroll back."
                  : 'Consolidated (SIP) bars from Alpaca, back to 2016: older ones download as you scroll back (collect-intraday.ps1 -Backfill gets them ahead of time).'
                : 'Older bars stay in the local cache once downloaded, so this history grows (scripts/install-collector.ps1 collects it daily).'
            }
          >
            <button
              type="button"
              className={styles.hintLink}
              onClick={() => {
                useUiStore.getState().openSidebar('quality');
              }}
            >
              {historyDepth(
                data.interval,
                data.historyStart,
                data.providerWindowDays,
                bars.at(-1)?.time,
                timeZone,
                data.source,
                info?.type,
              )}
            </button>
          </p>
        )}
        {!small && data !== undefined && data.provisionalFrom !== null && (
          <p
            className={styles.hint}
            title={
              coin
                ? "Alpaca serves a coin's bar about a minute after it ends: the newest minutes are built from the live quotes' midpoint, without volume, and never stored."
                : "The free consolidated (SIP) data is 15 minutes behind: the newest bars come from Yahoo until SIP serves them. With live prices on, the forming bar follows IEX's trades (one venue), and a minute Yahoo has not served yet is drawn from them alone, without volume."
            }
          >
            From {formatBarTime(data.provisionalFrom, timeZone).slice(-5)}: provisional (
            {coin
              ? 'live quotes), Alpaca is a minute behind'
              : `${streamed ? 'Yahoo, live price IEX' : 'Yahoo'}), SIP is 15 min behind`}
          </p>
        )}
        {!small && firstRun && bars.length > 0 && (
          <p className={styles.hint}>
            Press <kbd>/</kbd> to add an indicator
          </p>
        )}
      </LegendOHLC>
      {/* Clipped to the chart: a legend never shows over another panel (V-1). */}
      <div className={styles.paneLegends}>
        {paneViews.map((view) => {
          const top = paneLayout[view.instance.uid];
          return top === undefined ? null : (
            <div key={view.instance.uid} className={styles.paneLegend} style={{ top }}>
              <IndicatorLegend
                views={[view]}
                hoverIndex={hoverIndex}
                barCount={bars.length}
                decimals={paneDecimals(view.spec?.levels ?? [], decimals)}
                label={`${view.label} pane`}
              />
            </div>
          );
        })}
        {equity.settings !== null && paneLayout[EQUITY_GROUP] !== undefined && (
          <div className={styles.paneLegend} style={{ top: paneLayout[EQUITY_GROUP] }}>
            <EquityLegend
              lines={equity.lines}
              settings={equity.settings}
              index={hoverIndex ?? bars.length - 1}
            />
          </div>
        )}
        {lanes.legend !== null && paneLayout[LANES_GROUP] !== undefined && (
          <div className={styles.paneLegend} style={{ top: paneLayout[LANES_GROUP] }}>
            <LaneLegend
              lanes={lanes.legend}
              index={hoverIndex ?? bars.length - 1}
              decimals={decimals}
              height={(paneLayout[LANES_BOTTOM] ?? 0) - paneLayout[LANES_GROUP]}
            />
          </div>
        )}
        {spreadOn && paneLayout['spread'] !== undefined && (
          <div className={styles.paneLegend} style={{ top: paneLayout['spread'] }}>
            <SpreadLegend
              bar={spreadBars[hoverIndex ?? bars.length - 1]}
              loaded={spread.loaded}
              total={spread.total}
              error={spread.error}
            />
          </div>
        )}
      </div>
      <ChartView
        bars={bars}
        decimals={decimals}
        tick={tick}
        hasVolume={hasVolume}
        provisionalFrom={data?.provisionalFrom ?? null}
        regularHours={history.regularHours}
        viewKey={viewKey}
        display={display}
        timeZone={timeZone}
        chartType={chartType}
        lineSource={lineSource}
        scaleMode={scaleLock === null ? scaleMode : 'normal'}
        autoScale={autoScale}
        focus={focus}
        lines={lines}
        onHover={onHover}
        onVisibleRangeChange={onVisibleRangeChange}
        onPaneLayout={setPaneLayout}
        onAutoScaleChange={onAutoScaleChange}
        onEngine={onEngine}
        onContextMenu={(at) => {
          if (phone) return; // a long press there is the crosshair
          const i = engineRef.current?.barIndexAtClientX(at.x) ?? -1;
          const alert = at.price === null ? null : alertAt(at.y);
          setMenuAt({ ...at, bar: bars[i] ?? null, index: i, alert });
        }}
        theme={`${theme}/${accent}/${pnl}/${font}/${terminal ? 'terminal' : ''}`}
        backdrop={backdrop}
      />
      {look.navigator && !small && (
        <ChartNavigator engine={engine} bars={bars} timeZone={timeZone} />
      )}
      {forecastHover !== null && structure.forecast && forecast.data !== undefined && (
        <ForecastTooltip
          forecast={forecast.data}
          h={forecastHover.h}
          x={forecastHover.x}
          y={forecastHover.y}
          left={forecastHover.left}
          up={forecastHover.up}
          decimals={decimals}
        />
      )}
      {offLatest && (
        <IconButton
          className={styles.latest}
          label="Scroll to the latest bar"
          icon={<ChevronsRight size={18} />}
          tooltipSide="left"
          onClick={() => {
            engineRef.current?.scrollToLatest();
          }}
        />
      )}
      {active && contextMenu.shown !== null && (
        <ChartContextMenu
          at={contextMenu.shown}
          decimals={tick}
          alert={contextMenu.shown.alert}
          live={ownLive}
          bar={contextMenu.shown.bar?.time ?? null}
          forecastBar={
            replay.mode === 'off' &&
            contextMenu.shown.bar !== null &&
            contextMenu.shown.index >= MIN_FORECAST_BARS + structure.forecastSettings.k &&
            contextMenu.shown.bar.time !== bars.at(-1)?.time
              ? contextMenu.shown.bar.time
              : null
          }
          attrs={contextMenu.attrs}
          slot={slot}
          onClose={closeContextMenu}
          onResetView={() => {
            engineRef.current?.resetView();
          }}
        />
      )}
      {active && (
        <>
          <RemoveConfirm views={indicators.views} />
          {replay.mode !== 'off' && replay.symbol === symbol && (
            <ReplayBar bars={allBars} cursorIndex={cursorIndex} onStep={step} />
          )}
          <DrawingFloatToolbar />
          <IndicatorSettingsPanel views={indicators.views} />
          <DrawingSettingsPanel />
        </>
      )}
      {history.isLoadingOlder && (
        <p className={styles.olderPill} role="status">
          Loading older bars…
        </p>
      )}
      {showSkeleton && (
        <div className={styles.skeleton} aria-hidden="true">
          {Array.from({ length: 24 }, (_, i) => (
            <span key={i} style={{ height: `${String(30 + ((i * 37) % 45))}%` }} />
          ))}
        </div>
      )}
      {history.isError && (
        <div className={styles.overlay} role="alert">
          <p className={styles.overlayTitle}>
            Could not load {name} ({interval})
          </p>
          <p className={styles.overlayText}>{history.error?.message}</p>
          <button type="button" className={styles.retry} onClick={history.refetch}>
            Try again
          </button>
        </div>
      )}
      {data !== undefined && bars.length === 0 && !history.isError && !history.isLoading && (
        <div className={styles.overlay}>
          <p className={styles.overlayTitle}>No bars for {name}</p>
        </div>
      )}
    </div>
  );
});
