import { useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

import { isIntraday } from '../api/bars.ts';
import { apiPost } from '../api/client.ts';
import {
  alignToBars,
  computeBody,
  defaultParams,
  parseCompute,
  type IndicatorInfo,
} from '../api/indicators.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { formatPrice } from './formatNumber.ts';
import styles from './IndicatorsDialog.module.css';
import { chartLines } from './lab/labModel.ts';
import { MiniChart } from './lab/MiniChart.tsx';
import { useDebounced } from './lab/useDebounced.ts';
import { symbolName } from './symbolName.ts';

/** Bars of the chart the preview is drawn on (G7). */
export const PREVIEW_BARS = 120;
const WIDTH = 340;

/** The indicator on the chart's last bars, default inputs, as the backend computes it. */
export function IndicatorPreviewChart({ spec }: { spec: IndicatorInfo }) {
  const data = useChartDataStore((s) => s.data);
  const bars = useMemo(() => data?.bars.slice(-PREVIEW_BARS) ?? [], [data?.bars]);
  const series = data?.series ?? null;
  const daily = series !== null && !isIntraday(series.interval);
  const body =
    series === null || (spec.intradayOnly && daily)
      ? null
      : computeBody(series, bars, spec.id, defaultParams(spec));
  // Only the indicator the highlight settles on is computed, not each one the mouse passes.
  const settled = useDebounced(body);
  const query = useQuery({
    queryKey: ['indicator-preview', settled],
    queryFn: ({ signal }) => apiPost('/indicators/compute', settled, parseCompute, { signal }),
    enabled: settled !== null,
    staleTime: 60_000,
  });

  if (series === null || bars.length === 0) {
    return <p className={styles.previewNote}>Open a chart to see the indicator on it.</p>;
  }
  if (spec.intradayOnly && daily) {
    return (
      <p className={styles.previewNote}>
        Values on intraday bars only: on a {series.interval} chart it draws nothing.
      </p>
    );
  }
  if (query.isError && settled?.id === spec.id) {
    return <p className={styles.previewNote}>Could not draw the preview.</p>;
  }
  if (query.data?.id !== spec.id) {
    // A skeleton of the chart's height (UX10), so the inputs under it do not jump.
    return (
      <div className={styles.previewLoading} role="status">
        <span className="visually-hidden">Drawing the preview…</span>
        {Array.from({ length: 24 }, (_, i) => (
          <span key={i} aria-hidden="true" style={{ height: `${String(30 + ((i * 37) % 45))}%` }} />
        ))}
      </div>
    );
  }
  const { overlays, pane } = chartLines(
    spec,
    { ...query.data, outputs: alignToBars(bars, query.data) },
    undefined,
    bars.map((b) => b.volume),
  );
  return (
    <MiniChart
      title={`${symbolName(series.symbol)} · ${series.interval}, the last ${String(bars.length)} bars`}
      time={bars.map((b) => b.time)}
      close={bars.map((b) => b.close)}
      overlays={overlays}
      pane={pane}
      formatValue={(v) => formatPrice(v, data?.decimals ?? 2)}
      width={WIDTH}
    />
  );
}
