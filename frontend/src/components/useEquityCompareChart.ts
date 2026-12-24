import { useEffect, useMemo, type RefObject } from 'react';

import type { Bar } from '../api/bars.ts';
import {
  useEquityCompare,
  type EquityCompare,
  type EquityCompareResult,
} from '../api/equityCompare.ts';
import { extendedHoursOn } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { EQUITY_GROUP, type ChartEngine, type IndicatorLine } from '../chart/ChartEngine.ts';
import type { EquityLevel, EquityMarks } from '../chart/equityLayer.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useChartSetting } from '../store/workspaceStore.ts';
import { format, HIDDEN } from './formatNumber.ts';

/** The three buyers' colours (the ESPP's is the `espp_price` indicator's). */
export const EQUITY_COLORS = { regular: '#2962FF', espp: '#7E57C2', rsu: '#00897B' } as const;
export type EquityBuyer = keyof typeof EQUITY_COLORS;
export const EQUITY_LABELS: Record<EquityBuyer, string> = {
  regular: 'Regular',
  espp: 'ESPP',
  rsu: 'RSU',
};

export const UNIT_LABELS: Record<EquityCompare['unit'], string> = {
  money: '$',
  percent: '%',
  annual: 'Annual %',
};

type BuyerResult = EquityCompareResult['espp'];
type Series = (number | null)[];

/** A buyer's values in the panel's unit (money, %, annual %), gross or net. */
function unitValues(b: BuyerResult, s: EquityCompare): Series {
  if (s.unit === 'money') return s.net ? b.net : b.gross;
  if (s.unit === 'percent') return s.net ? b.net_pct : b.gross_pct;
  return s.net ? b.annual_net : b.annual_gross;
}

/** The first bar at or after `seconds` (null: past the last). */
function barAt(times: readonly number[], seconds: number): number | null {
  const i = times.findIndex((t) => t >= seconds);
  return i < 0 ? null : i;
}

/** The comparison of the chart at `slot` (null settings: no panel; no query until a day). */
export function useChartEquityCompare(slot: number) {
  const settings = useChartSetting(slot, 'equityCompare');
  const symbol = useChartSetting(slot, 'symbol');
  const interval = useChartSetting(slot, 'interval');
  const adjusted = useChartSetting(slot, 'adjusted');
  const extendedSetting = useChartSetting(slot, 'extended');
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const extended = extendedHoursOn(extendedSetting, interval, info?.hasExtendedHours === true);
  const time = settings?.time ?? null;
  const query = useEquityCompare(
    settings === null || time === null
      ? null
      : { symbol, interval, adjusted, extended, settings: { ...settings, time } },
  );
  return { settings, query };
}

/**
 * The Equity compare panel on a chart (ES3a): its comparison (shared with the panel by query
 * key), the marks on the price pane, the gain pane's lines, and "Pick on chart" (a click on a bar
 * sets the purchase day, Esc cancels).
 */
export function useEquityCompareChart(
  slot: number,
  active: boolean,
  bars: readonly Bar[],
  engineRef: RefObject<ChartEngine | null>,
): {
  lines: readonly IndicatorLine[];
  marks: EquityMarks | null;
  result: EquityCompareResult | null;
  settings: EquityCompare | null;
} {
  const { settings, query } = useChartEquityCompare(slot);
  const hidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const result = settings?.time == null ? null : (query.data ?? null);

  const times = useMemo(() => bars.map((bar) => barSeconds(bar.time)), [bars]);
  const at = useMemo(() => new Map(times.map((t, i) => [t, i])), [times]);
  // The response's bars by chart index (a replay shows fewer; history pages more).
  const indexOf = useMemo(
    () => (result === null ? null : result.time.map((t) => at.get(t) ?? -1)),
    [result, at],
  );

  const marks = useMemo((): EquityMarks | null => {
    if (result === null || settings === null || indexOf === null) return null;
    const buy = indexOf[0];
    if (buy === undefined || buy < 0) return null;
    const flat = (label: string, color: string, price: number): EquityLevel => ({
      label,
      color,
      before: price,
      after: price,
      dashed: false,
    });
    const be = (label: string, color: string, b: EquityCompareResult['espp_breakeven']) => ({
      label,
      color,
      before: settings.net ? b.net_before : b.gross,
      after: settings.net ? b.net_after : b.gross,
      dashed: true,
    });
    const levels: EquityLevel[] = [
      flat('Regular cost', EQUITY_COLORS.regular, result.r0),
      flat('ESPP cost', EQUITY_COLORS.espp, result.e0),
      be('Break-even', EQUITY_COLORS.espp, result.espp_breakeven),
    ];
    if (settings.regular_breakeven) {
      levels.push(be('Regular break-even', EQUITY_COLORS.regular, result.regular_breakeven));
    }
    if (result.a !== null) levels.push(flat('RSU grant value', EQUITY_COLORS.rsu, result.a));
    if (settings.rsu_breakeven && result.rsu_breakeven !== null) {
      levels.push(be('RSU break-even', EQUITY_COLORS.rsu, result.rsu_breakeven));
    }
    const lookback = times.findIndex((t) => t > result.lookback_start);
    return {
      buy,
      lookback: lookback <= 0 ? null : lookback - 1,
      min: at.get(result.min_time) ?? null,
      minPrice: result.min_price,
      vest: result.vest_time === null ? null : barAt(times, result.vest_time),
      capital: barAt(times, result.capital_time),
      sale: settings.sale_time === null ? null : barAt(times, settings.sale_time),
      levels,
    };
  }, [result, settings, indexOf, times, at]);
  useEffect(() => {
    engineRef.current?.setEquity(marks);
  }, [engineRef, marks]);

  const lines = useMemo((): readonly IndicatorLine[] => {
    if (result === null || settings === null || indexOf === null) return [];
    const n = bars.length;
    const values = (from: Series, keep: (i: number) => boolean = () => true): Series => {
      const out: Series = new Array<number | null>(n).fill(null);
      indexOf.forEach((at, i) => {
        if (at >= 0 && keep(i)) out[at] = from[i] ?? null;
      });
      return out;
    };
    const line = (output: string, color: string, v: Series, style = {}): IndicatorLine => ({
      key: `${EQUITY_GROUP}:${output}`,
      group: EQUITY_GROUP,
      output,
      ownPane: true,
      plot: 'line',
      values: v,
      color,
      lineWidth: 2,
      visible: true,
      style: { ...(settings.unit === 'money' ? {} : { format: 'fraction' }), ...style },
      ...(settings.unit === 'money'
        ? { axis: hidden ? () => HIDDEN : (v: number) => format(v, 'money') }
        : {}),
      displayShift: 0,
      levels: [],
      levelFill: null,
    });
    const out: IndicatorLine[] = [];
    if (settings.show_regular) {
      out.push(
        line('regular', EQUITY_COLORS.regular, values(unitValues(result.regular, settings))),
      );
    }
    if (settings.show_espp) {
      // The gap to the regular buyer tinted (the ESPP's advantage).
      const tint = settings.show_regular
        ? { fill_to: 'regular', fill: 'rgba(126, 87, 194, 0.12)' }
        : {};
      out.push(line('espp', EQUITY_COLORS.espp, values(unitValues(result.espp, settings)), tint));
    }
    if (settings.show_rsu && result.rsu !== null && settings.unit !== 'annual') {
      const rsu = unitValues(result.rsu, settings);
      const vest = result.vest_time;
      if (vest === null) out.push(line('rsu', EQUITY_COLORS.rsu, values(rsu)));
      else {
        // Dashed while unvested (to the vest bar, joined to the solid part).
        const vested = (i: number) => (result.time[i] ?? 0) >= vest;
        const unvested = (i: number) => !vested(i) || !vested(i - 1);
        out.push(
          line('rsu_unvested', EQUITY_COLORS.rsu, values(rsu, unvested), {
            line_style: 'dashed',
          }),
          line('rsu', EQUITY_COLORS.rsu, values(rsu, vested)),
        );
      }
    }
    const first = out[0];
    if (first !== undefined) out[0] = { ...first, levels: [0] };
    return out;
  }, [result, settings, indexOf, bars.length, hidden]);

  // Pick on chart: the next click on a bar of the active chart sets the purchase day.
  const picking = useUiStore((s) => s.equityPick) && active;
  useEffect(() => {
    const engine = engineRef.current;
    if (!picking || engine === null) return;
    const element = engine.element();
    const done = () => {
      useUiStore.getState().setEquityPick(false);
    };
    const onPick = (event: PointerEvent) => {
      const index = engine.barIndexAtClientX(event.clientX);
      const bar = index === null ? undefined : bars[index];
      if (event.button !== 0 || bar === undefined) return;
      event.stopPropagation();
      useChartStore.getState().setEquityCompare({ time: barSeconds(bar.time), sale_time: null });
      done();
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') done();
    };
    element.addEventListener('pointerdown', onPick, true);
    window.addEventListener('keydown', onKey);
    return () => {
      element.removeEventListener('pointerdown', onPick, true);
      window.removeEventListener('keydown', onKey);
    };
  }, [picking, engineRef, bars]);

  return { lines, marks, result, settings };
}
