import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { type HorizonStats, type StudyResult, useStudyActions } from '../api/eventResearch.ts';
import { useSymbols } from '../api/market.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { CsvButton } from '../components/CsvButton.tsx';
import { csvFileName } from '../components/csv.ts';
import { eventOccurrences, eventSummary, zonesOf } from '../components/csvTables.ts';
import { computedAgo, formatBarTime } from '../components/formatClock.ts';
import { format, plural } from '../components/formatNumber.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { VirtualTable } from '../components/VirtualTable.tsx';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { LineChart } from './LineChart.tsx';
import styles from './Research.module.css';

const pct = (x: number | null | undefined) => format(x, 'fraction', { signed: true });
const rate = (x: number | null | undefined) => format(x, 'fraction');
const stat = (x: number | null | undefined) => format(x, 'stat');
const count = (n: number) => format(n, 'count');
/** A count and its word, the count through `format` (1,300 dates). */
const range = (b: HorizonStats['mean_ci'], show = pct) =>
  b == null ? '' : ` (${show(b.low)} to ${show(b.high)})`;

/** The study's answer (NT5): each horizon's numbers, the average path, the occurrences (a click
 *  opens the chart at that bar), the CSV files and Watch this. */
export function EventResults({ result }: { result: StudyResult }) {
  const zone = useDisplayTimeZone();
  const symbols = useSymbols().data;
  const zoneOf = zonesOf(symbols);
  const preferred = useSettingsStore((s) => s.quant.event_horizon);
  const { watch } = useStudyActions();
  const showToast = useUiStore((s) => s.showToast);
  const [variant, setVariant] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const v = result.variants[variant] ?? result.variants[0];
  const horizons = result.horizons;
  const horizon =
    picked !== null && horizons.includes(picked)
      ? picked
      : horizons.includes(preferred)
        ? preferred
        : (horizons[0] ?? 1);
  const at = horizons.indexOf(horizon);
  const stats = v?.horizons[at];
  const occurrences = result.occurrences.filter((o) => o.variant === variant);
  const swept = result.variants.length > 1;
  const daily = result.request.interval === '1D';

  const open = (symbol: string, time: number) => {
    const chart = useChartStore.getState();
    if (chart.symbol !== symbol) chart.setSymbol(symbol);
    chart.setInterval(result.request.interval);
    if (daily)
      useChartDataStore.getState().focusDay(new Date(time * 1000).toISOString().slice(0, 10));
    else useChartDataStore.getState().focusBar(time);
    useUiStore.getState().setView('chart');
  };
  const when = (symbol: string, time: number) =>
    daily
      ? formatBarTime(new Date(time * 1000).toISOString().slice(0, 10), zone)
      : formatBarTime(time, zoneOf(symbol) ?? zone);
  const watchIt = () => {
    watch.mutate(
      { id: result.id, variant, horizon },
      {
        onSuccess: () => {
          showToast(
            `Created watcher: ${result.request.title}, with a ${plural(horizon, 'bar')} follow-up`,
          );
        },
      },
    );
  };
  const watchOff =
    result.watch_why ??
    (stats?.too_few === true
      ? `Too few occurrences at ${plural(horizon, 'bar')}: a watcher needs a studied edge.`
      : null);

  return (
    <>
      <dl className={styles.facts} aria-label="The study">
        <dt>Computed</dt>
        <dd>{datesIn(computedAgo(result.computed_at, zone))}</dd>
        <dt>Symbols</dt>
        <dd>{`${count(result.studied)} studied of ${count(result.set_size)}`}</dd>
        {result.left_out.length > 0 && (
          <>
            <dt>Left out</dt>
            <dd>{result.left_out.map((l) => `${l.symbol}: ${l.reason}`).join('; ')}</dd>
          </>
        )}
        <dt>Occurrences</dt>
        <dd>
          {result.occurrences_total > result.occurrences.length
            ? `${count(result.occurrences_total)}, the newest ${count(result.occurrences.length)} listed`
            : count(result.occurrences_total)}
        </dd>
        <dt>Costs</dt>
        <dd>{result.costs}</dd>
        <dt>Tests</dt>
        <dd data-digits>
          {`${plural(result.family, 'p-value')} in this run's family, ${result.fdr_method.toUpperCase()} q ≤ ${stat(result.fdr_q)}; block bootstrap of ${count(result.draws)} draws in blocks of ${plural(result.block, 'date')}; ${plural(result.tried, 'condition')} tried on this set so far`}
        </dd>
      </dl>
      <p className={styles.note}>{result.survivorship}</p>
      {result.events_pending > 0 && (
        <p className={styles.warning} role="note">
          {`The calendar of ${plural(result.events_pending, 'symbol')} is still being read: run again in a while to include it.`}
        </p>
      )}

      <div className={styles.bar}>
        {swept && (
          <label className={styles.field}>
            Variant
            <select
              value={variant}
              onChange={(event) => {
                setVariant(Number(event.target.value));
              }}
            >
              {result.variants.map((x, i) => (
                <option key={i} value={i}>
                  {`Value ${format(x.value, 'number')}`}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className={styles.field}>
          Horizon
          <select
            value={horizon}
            onChange={(event) => {
              setPicked(Number(event.target.value));
            }}
          >
            {horizons.map((h) => (
              <option key={h} value={h}>
                {plural(h, 'bar')}
              </option>
            ))}
          </select>
        </label>
        <Button variant="primary" onClick={watchIt} disabled={watchOff !== null || watch.isPending}>
          Watch this
        </Button>
        <CsvButton
          name="event study summary"
          table={() => eventSummary(result)}
          file={() => csvFileName([result.request.title, 'summary'])}
        />
        <CsvButton
          name="event study occurrences"
          table={() => eventOccurrences(result, zoneOf)}
          file={() => csvFileName([result.request.title, 'occurrences'])}
        />
      </div>
      {watchOff !== null && <p className={styles.note}>{watchOff}</p>}
      {watch.isError && (
        <p className={styles.error} role="alert">
          {errorText(watch.error)}
        </p>
      )}

      <div className={styles.matrixFrame}>
        <table className={styles.table} aria-label="Each horizon">
          <thead>
            <tr>
              <th scope="col">Horizon</th>
              <th scope="col">Counted</th>
              <th scope="col">Mean net</th>
              <th scope="col">Median</th>
              <th scope="col">5 to 95 %</th>
              <th scope="col">Hit rate</th>
              <th scope="col">Baseline</th>
              <th scope="col">Edge</th>
              <th scope="col">p</th>
              <th scope="col">q</th>
              <th scope="col">Newey-West t</th>
              <th scope="col">Random times</th>
              <th scope="col">MFE / MAE</th>
            </tr>
          </thead>
          <tbody>
            {(v?.horizons ?? []).map((h) => (
              <tr key={h.horizon} data-selected={h.horizon === horizon || undefined}>
                <th scope="row">{plural(h.horizon, 'bar')}</th>
                <td>{`${count(h.n)} on ${plural(h.dates, 'date')}`}</td>
                {h.too_few ? (
                  <td colSpan={11} className={styles.note}>
                    {`Too few: ${count(h.n)} of the ${count(result.minimum)} a horizon needs (Settings › Quant)`}
                  </td>
                ) : (
                  <>
                    <td>
                      {pct(h.mean_net)}
                      {range(h.mean_ci)}
                    </td>
                    <td>{pct(h.median_net)}</td>
                    <td>
                      {h.quantiles?.length === 5
                        ? `${pct(h.quantiles[0])} to ${pct(h.quantiles[4])}`
                        : '—'}
                    </td>
                    <td>
                      {rate(h.hit_rate)}
                      {range(h.hit_ci, rate)}
                    </td>
                    <td>{`${pct(h.baseline_mean)}, hit ${rate(h.baseline_hit)}`}</td>
                    <td>
                      {pct(h.edge)}
                      {range(h.edge_ci)}
                    </td>
                    <td data-digits>{stat(h.p)}</td>
                    <td data-digits>{h.significant ? `${stat(h.q)} (significant)` : stat(h.q)}</td>
                    <td>
                      {format(h.nw_t, 'ratio')} <span data-digits>(p {stat(h.nw_p)})</span>
                    </td>
                    <td>
                      {h.random_percentile == null
                        ? '—'
                        : `${pct(h.random_mean)}; above ${format(h.random_percentile, 'percent')} of them`}
                    </td>
                    <td>{`${pct(h.mfe)} / ${pct(h.mae)}`}</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {stats !== undefined && !stats.too_few && (
        <>
          <h3
            className={styles.subhead}
          >{`By year and by regime, at ${plural(horizon, 'bar')}`}</h3>
          <div className={styles.matrixFrame}>
            <table className={styles.table} aria-label="By year and by regime">
              <thead>
                <tr>
                  <th scope="col">Group</th>
                  <th scope="col">Counted</th>
                  <th scope="col">Mean net</th>
                  <th scope="col">Hit rate</th>
                </tr>
              </thead>
              <tbody>
                {[...(stats.years ?? []), ...(stats.regimes ?? [])].map((g) => (
                  <tr key={g.label}>
                    <th scope="row">{g.label}</th>
                    <td>{count(g.n)}</td>
                    <td>{pct(g.mean_net)}</td>
                    <td>{rate(g.hit_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {v !== undefined && v.path.length > 0 && (
        <>
          <h3 className={styles.subhead}>The average path</h3>
          <LineChart
            time={v.path.map((p) => `Bar ${count(p.bar)}`)}
            lines={[
              { name: 'Mean', values: v.path.map((p) => p.mean ?? null) },
              { name: 'Baseline', values: v.path.map((p) => p.baseline ?? null) },
            ]}
            band={{
              low: v.path.map((p) => p.low ?? null),
              high: v.path.map((p) => p.high ?? null),
            }}
            level={0}
            label="The average net path after an occurrence, with its 10 to 90 % band and the baseline"
            title="Average path after the event"
            readout={(i) => {
              const p = v.path[i];
              return p === undefined
                ? ''
                : `Bar ${count(p.bar)}: mean ${pct(p.mean)}, 10 to 90 % ${pct(p.low)} to ${pct(p.high)}, baseline ${pct(p.baseline)}`;
            }}
          />
        </>
      )}

      {v !== undefined && v.symbols.length > 1 && (
        <>
          <h3 className={styles.subhead}>{`Each symbol, at ${plural(horizon, 'bar')}`}</h3>
          <div className={styles.matrixFrame}>
            <table className={styles.table} aria-label="Each symbol">
              <thead>
                <tr>
                  <th scope="col">Symbol</th>
                  <th scope="col">Counted</th>
                  <th scope="col">Mean net</th>
                  <th scope="col">Hit rate</th>
                  <th scope="col">q</th>
                </tr>
              </thead>
              <tbody>
                {v.symbols.map((s) => {
                  const x = s.horizons[at];
                  return (
                    <tr key={s.symbol}>
                      <th scope="row">{s.symbol}</th>
                      <td>{count(x?.n ?? 0)}</td>
                      <td>{pct(x?.mean_net)}</td>
                      <td>{rate(x?.hit_rate)}</td>
                      <td data-digits>{stat(x?.q)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h3 className={styles.subhead}>Occurrences</h3>
      {occurrences.length === 0 ? (
        <p className={styles.note}>None: X never happened on these symbols.</p>
      ) : (
        <VirtualTable
          label="Occurrences"
          className={`${styles.matrixFrame ?? ''} ${styles.virtual ?? ''} ${styles.picking ?? ''}`}
          tableClassName={styles.table}
          count={occurrences.length}
          head={
            <tr>
              <th scope="col">Symbol</th>
              <th scope="col">Bar</th>
              <th scope="col">Entry</th>
              {horizons.map((h) => (
                <th key={h} scope="col">
                  {plural(h, 'bar')}
                </th>
              ))}
              <th scope="col">MFE / MAE</th>
            </tr>
          }
          row={(i) => {
            const o = occurrences[i];
            if (o === undefined) return null;
            return (
              <tr
                key={`${o.symbol}-${String(o.time)}`}
                onClick={() => {
                  open(o.symbol, o.time);
                }}
              >
                <th scope="row">{o.symbol}</th>
                <td>{when(o.symbol, o.time)}</td>
                <td>
                  {format(o.entry, 'price', {
                    decimals: symbols?.find((x) => x.symbol === o.symbol)?.decimals ?? 2,
                  })}
                </td>
                {horizons.map((h, k) => (
                  <td key={h} data-counted={o.counted[k] === true || undefined}>
                    {o.nets[k] == null ? 'open' : pct(o.nets[k])}
                  </td>
                ))}
                <td>{`${pct(o.mfe)} / ${pct(o.mae)}`}</td>
              </tr>
            );
          }}
        />
      )}
      <p className={styles.note}>
        A click opens the chart at that bar. A study of the past, not a promise: the edge is net of
        the costs above, and an occurrence counts once per episode (the next is after its window).
      </p>
    </>
  );
}
