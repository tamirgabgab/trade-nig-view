import { useQuery } from '@tanstack/react-query';
import { Star } from 'lucide-react';
import { useMemo } from 'react';

import { isIntraday } from '../api/bars.ts';
import { apiPost } from '../api/client.ts';
import {
  alignToBars,
  computeBody,
  defaultParams,
  parseCompute,
  type IndicatorInfo,
  type ParamValue,
} from '../api/indicators.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { formatPrice } from './formatNumber.ts';
import styles from './IndicatorsDialog.module.css';
import { chartLines } from './lab/labModel.ts';
import { MiniChart } from './lab/MiniChart.tsx';

/** Bars of the chart the preview is drawn on (G7). */
export const PREVIEW_BARS = 120;
const WIDTH = 340;

function shown(spec: IndicatorInfo, name: string, value: ParamValue | undefined): string {
  const param = spec.params.find((p) => p.name === name);
  if (typeof value === 'boolean') return value ? 'on' : 'off';
  const option = param?.options.indexOf(String(value)) ?? -1;
  return option >= 0 ? (param?.optionLabels[option] ?? String(value)) : String(value);
}

/** The indicator on the chart's last bars, default inputs, as the backend computes it. */
function PreviewChart({ spec }: { spec: IndicatorInfo }) {
  const data = useChartDataStore((s) => s.data);
  const bars = useMemo(() => data?.bars.slice(-PREVIEW_BARS) ?? [], [data?.bars]);
  const series = data?.series ?? null;
  const daily = series !== null && !isIntraday(series.interval);
  const body =
    series === null || (spec.intradayOnly && daily)
      ? null
      : computeBody(series, bars, spec.id, defaultParams(spec));
  const query = useQuery({
    queryKey: ['indicator-preview', body],
    queryFn: ({ signal }) => apiPost('/indicators/compute', body, parseCompute, { signal }),
    enabled: body !== null,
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
  if (query.isError) {
    return <p className={styles.previewNote}>Could not draw the preview.</p>;
  }
  if (query.data === undefined) {
    return (
      <p className={`${styles.previewNote} ${styles.previewLoading}`} role="status">
        Drawing the preview…
      </p>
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
      title={`${series.symbol} · ${series.interval}, the last ${String(bars.length)} bars`}
      time={bars.map((b) => b.time)}
      close={bars.map((b) => b.close)}
      overlays={overlays}
      pane={pane}
      formatValue={(v) => formatPrice(v, data?.decimals ?? 2)}
      width={WIDTH}
    />
  );
}

/**
 * The indicators dialog's right column (ADR 0076): the highlighted indicator's name, description
 * and default inputs, drawn on the chart, with Add, Learn and its favourite toggle.
 */
export function IndicatorPreview({
  spec,
  full,
  onAdd,
  onLearn,
}: {
  spec: IndicatorInfo;
  /** The chart has the most indicators it takes. */
  full: boolean;
  onAdd: () => void;
  onLearn: () => void;
}) {
  const favourite = useIndicatorPicks((s) => s.favourites.includes(spec.id));
  const toggleFavourite = useIndicatorPicks((s) => s.toggleFavourite);
  const params = defaultParams(spec);

  return (
    <section className={styles.preview} aria-label="Preview">
      <h3 className={styles.previewTitle}>
        {spec.name} <span className={styles.short}>{spec.shortName}</span>
      </h3>
      {spec.intradayOnly && <span className={styles.tag}>Intraday only</span>}
      <p className={styles.description}>{spec.description}</p>
      <PreviewChart spec={spec} />
      {spec.params.length > 0 && (
        <dl className={styles.inputs}>
          {spec.params.map((p) => (
            <div key={p.name}>
              <dt>{p.label}</dt>
              <dd>{shown(spec, p.name, params[p.name])}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className={styles.actions}>
        <button type="button" className={styles.add} disabled={full} onClick={onAdd}>
          Add to chart
        </button>
        <button type="button" className={styles.secondary} onClick={onLearn}>
          Learn
        </button>
        <button
          type="button"
          className={styles.secondary}
          aria-pressed={favourite}
          title="Favourite (F in the list)"
          onClick={() => {
            toggleFavourite(spec.id);
          }}
        >
          <Star size={14} aria-hidden="true" className={favourite ? styles.starOn : undefined} />
          Favourite
        </button>
      </div>
    </section>
  );
}
