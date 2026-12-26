import { useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { SWEEP_METRICS, SWEEP_PARAMS } from '../api/equitySweep.ts';
import { equitySweepBody } from '../api/equityCompare.ts';
import { firstPanel, useChartStore } from '../store/chartStore.ts';
import { useEquitySweepStore } from '../store/equitySweepStore.ts';
import { usePanelWidthStore } from '../store/panelWidthStore.ts';
import styles from './BacktestPanel.module.css';
import { caseAxes, day, paramValue, showCase, sweepValue } from './equitySweepCase.ts';
import { EquitySweepHeat } from './EquitySweepHeat.tsx';
import { EquitySweepHistogram } from './EquitySweepHistogram.tsx';
import { EquitySweepLine } from './EquitySweepLine.tsx';
import own from './EquitySweepPanel.module.css';
import f from './ForecastPanel.module.css';
import { currencySign, format } from './formatNumber.ts';
import { ResizeHandle } from './ResizeHandle.tsx';
import { symbolName } from './symbolName.ts';

/** Room the chart above keeps, and the least the panel takes. */
const CHART_ROOM = 200;
const MIN = 220;
/** The most cases a bin lists. */
const LISTED = 100;

/**
 * The Equity compare sweep's results under the chart (ES3c), in the backtest's row: the cases'
 * statistics, their histogram (a bin lists its cases), and the metric against the swept
 * parameter (a line) or the two (a heatmap). A case shows on the chart: the Compare tab at its
 * purchase day, read at its sale.
 */
export function EquitySweepPanel({ className }: { className?: string | undefined }) {
  const r = useEquitySweepStore((s) => s.result);
  const key = useEquitySweepStore((s) => s.key);
  const show = useEquitySweepStore((s) => s.show);
  const saved = usePanelWidthStore((s) => s.results);
  const height = Math.max(Math.min(saved, window.innerHeight - CHART_ROOM), MIN);
  const settings = useChartStore((s) => s.equityCompare);
  const symbol = useChartStore((s) => s.symbol);
  const adjusted = useChartStore((s) => s.adjusted);
  const code = useSymbols().data?.find((s) => s.symbol === r?.symbol)?.currency;
  const [bin, setBin] = useState<number | null>(null);
  const [cursor, setCursor] = useState<number | null>(null);
  // A new run: no bin or case picked in it yet.
  const [shown, setShown] = useState(r);
  if (shown !== r) {
    setShown(r);
    setBin(null);
    setCursor(null);
  }
  if (r === null) return null;
  const currency = code === undefined ? undefined : currencySign(code);
  const stale = JSON.stringify(equitySweepBody(symbol, adjusted, settings ?? firstPanel())) !== key;
  const value = (v: number | null | undefined) => sweepValue(v, r.metric, currency);
  const { stats } = r;
  const winner = r.metric === 'winner';
  const axes = `${SWEEP_PARAMS[r.x_param].label}${r.y_param === null ? '' : ` × ${SWEEP_PARAMS[r.y_param].label}`}`;
  const n = stats.count + stats.skipped;
  const caseText = (k: number) => {
    const { x, y } = caseAxes(r, k);
    // The swept terms the days do not already say.
    const terms = (
      [
        [r.x_param, x],
        [r.y_param, y],
      ] as const
    )
      .flatMap(([p, v]) =>
        p === null || v === undefined || SWEEP_PARAMS[p].kind === 'date' ? [] : [paramValue(v, p)],
      )
      .join(', ');
    const shown = terms === '' ? '' : ` (${terms})`;
    const bought = `Bought ${day(r.t0[k] ?? 0)}`;
    if (r.value[k] == null) return `${bought}${shown}: skipped`;
    return `${bought}, sold ${day(r.sale[k] ?? 0)}${shown}: ${value(r.value[k])}`;
  };
  const caseButton = (label: string, k: number | null) =>
    k !== null && (
      <button
        type="button"
        className={own.case}
        onClick={() => {
          showCase(r, k);
        }}
      >
        {label}: {caseText(k)}
      </button>
    );
  const lo = bin === null ? 0 : (r.edges[bin] ?? 0);
  const hi = bin === null ? 0 : (r.edges[bin + 1] ?? 0);
  const last = bin === r.counts.length - 1;
  const inBin = (v: number | null): v is number =>
    v !== null && (winner ? (bin === 1) === v > 0 : v >= lo && (v < hi || (last && v <= hi)));
  const listed =
    bin === null
      ? []
      : r.value
          .map((v, k) => [v, k] as const)
          .filter((c): c is readonly [number, number] => inBin(c[0]))
          .sort((a, b) => b[0] - a[0]);

  return (
    <section
      className={[styles.panel, className].join(' ')}
      style={{ height }}
      aria-label="Equity sweep results"
    >
      <ResizeHandle panel="results" edge="top" label="Resize the results panel" />
      <header className={styles.header}>
        <span className={styles.title}>
          Equity sweep: {SWEEP_METRICS[r.metric].label} by {axes} · {symbolName(r.symbol)}
          {stale && ' · the settings changed since this run'}
        </span>
        <button
          type="button"
          className={styles.close}
          aria-label="Close the sweep results"
          onClick={() => {
            show(false);
          }}
        >
          ×
        </button>
      </header>
      <div className={styles.body}>
        <p className={f.summary}>
          {winner
            ? `The ESPP buyer comes out ahead in ${format(stats.above_zero, 'fraction')} of the cases.`
            : `Median ${value(stats.median)} · mean ${value(stats.mean)} · P10 ${value(stats.p10)} · P90 ${value(stats.p90)} · above 0: ${format(stats.above_zero, 'fraction')}.`}{' '}
          {format(stats.count, 'count')} of {format(n, 'count')} cases
          {stats.skipped > 0 &&
            ` (${format(stats.skipped, 'count')} skipped: no sale bar yet, no grant value, or the RSU not vested by the sale)`}
          .
        </p>
        {stats.independent !== null && (
          <p className={f.note}>
            The purchases overlap: about {format(stats.independent, 'count')} of them have holding
            periods that do not overlap, so the cases are not {format(stats.count, 'count')}{' '}
            independent results.
          </p>
        )}
        {!winner && (
          <p className={own.extremes}>
            {caseButton('Best', stats.best)}
            {caseButton('Worst', stats.worst)}
          </p>
        )}
        <div className={own.plots}>
          <EquitySweepHistogram result={r} currency={currency} selected={bin} onSelect={setBin} />
          {r.y_param === null ? (
            <EquitySweepLine
              result={r}
              currency={currency}
              cursor={cursor}
              onCursor={setCursor}
              onPick={(k) => {
                showCase(r, k);
              }}
            />
          ) : (
            <EquitySweepHeat
              result={r}
              cursor={cursor}
              onCursor={setCursor}
              onPick={(k) => {
                showCase(r, k);
              }}
            />
          )}
        </div>
        <p id="equity-sweep-readout" className={f.summary} aria-live="polite">
          {cursor === null
            ? 'Point at a case to read it; click it to show it on the chart.'
            : caseText(cursor)}
        </p>
        {bin !== null && (
          <table className={f.table} aria-label="The bin's cases">
            <caption className={own.caption}>
              {format(listed.length, 'count')} cases in the bin
              {listed.length > LISTED && `, the first ${format(LISTED, 'count')} shown`}
            </caption>
            <tbody>
              {listed.slice(0, LISTED).map(([, k]) => (
                <tr key={k}>
                  <td>{caseButton('Show', k)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className={f.note}>
          By section 102 as read in official documents on 26 December 2026, each gain in the share’s
          currency. An estimate, not tax advice.
        </p>
      </div>
    </section>
  );
}
