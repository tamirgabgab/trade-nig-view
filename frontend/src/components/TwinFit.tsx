import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { useSymbols } from '../api/market.ts';
import {
  DISTRIBUTIONS,
  fetchShuffleRange,
  fitTwin,
  isSynthetic,
  type ReturnShape,
  type TwinStats,
} from '../api/synthetic.ts';
import { useTradingDays } from '../api/tradingDays.ts';
import { datesIn } from './calendar.ts';
import { DateField } from './DateField.tsx';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { FIRST_DAY, today } from './syntheticChecks.ts';
import styles from './SyntheticSymbolDialog.module.css';

const ROWS: readonly [string, (s: TwinStats) => string][] = [
  ['Mean a year', (s) => format(s.meanPct, 'percent', { signed: true })],
  ['Daily σ × √year', (s) => format(s.volPct, 'percent')],
  ['Skewness', (s) => (s.skewness === null ? 'none' : format(s.skewness, 'number'))],
  [
    'Excess kurtosis',
    (s) => (s.excessKurtosis === null ? '∞' : format(s.excessKurtosis, 'number')),
  ],
  ['Memory (lag 1)', (s) => format(s.autocorrelation, 'number')],
];

const label = (id: string) => DISTRIBUTIONS.find((d) => d.id === id)?.label ?? id;

/** A synthetic twin (TY5): K2's parameters fitted to a market symbol's range, which fill the
 *  form's fields; the source's statistics beside the twin's, every family's AIC, each
 *  parameter's method and what was held or left out. */
export function TwinFit({ onFit }: { onFit: (shape: Partial<ReturnShape>) => void }) {
  const client = useQueryClient();
  const symbols = (useSymbols().data ?? []).filter((info) => !isSynthetic(info));
  const [source, setSource] = useState('');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [rangeError, setRangeError] = useState<string | null>(null);
  const picked = useRef('');
  const days = useTradingDays(source === '' ? null : source);
  const fit = useMutation({
    mutationFn: fitTwin,
    onSuccess: (twin) => {
      // The family, the mean, sigma and the layers; the "exact" choice stays the user's.
      const fitted: Partial<ReturnShape> = { ...twin.shape };
      delete fitted.exact;
      onFit(fitted);
    },
  });
  const pick = (symbol: string) => {
    picked.current = symbol;
    setSource(symbol);
    setStart('');
    setEnd('');
    setRangeError(null);
    fit.reset();
    if (symbol === '') return;
    fetchShuffleRange(client, { source: symbol, seed: 0 })
      .then((range) => {
        if (picked.current !== symbol) return; // an older pick's answer
        setStart((s) => (s === '' ? range.start : s));
        setEnd((e) => (e === '' ? range.end : e));
      })
      .catch((e: unknown) => {
        if (picked.current === symbol) setRangeError(e instanceof Error ? e.message : String(e));
      });
  };
  const twin = fit.data;
  const ready = source !== '' && start !== '' && end !== '' && !fit.isPending;
  return (
    <details className={styles.layers}>
      <summary>Fit to a symbol</summary>
      <div className={styles.field}>
        <label htmlFor="twin-source">Fit source</label>
        <select
          id="twin-source"
          className={panel.control}
          value={source}
          onChange={(event) => {
            pick(event.target.value);
          }}
        >
          <option value="">Pick a symbol…</option>
          {symbols.map((info) => (
            <option key={info.symbol} value={info.symbol}>
              {info.display} · {info.name}
            </option>
          ))}
        </select>
      </div>
      <div className={styles.field}>
        <label htmlFor="twin-start">Fit from</label>
        <DateField
          id="twin-start"
          label="Fit from"
          className={panel.control}
          value={start}
          min={FIRST_DAY}
          max={today()}
          days={days}
          onChange={setStart}
        />
      </div>
      <div className={styles.field}>
        <label htmlFor="twin-end">Fit to</label>
        <DateField
          id="twin-end"
          label="Fit to"
          className={panel.control}
          value={end}
          min={FIRST_DAY}
          max={today()}
          days={days}
          onChange={setEnd}
        />
      </div>
      <button
        type="button"
        className={styles.link}
        disabled={!ready}
        onClick={() => {
          fit.mutate({ source, start, end });
        }}
      >
        {fit.isPending ? 'Fitting…' : 'Fit the fields'}
      </button>
      {rangeError !== null && (
        <p className={styles.error} role="alert">
          No range: {rangeError}
        </p>
      )}
      {fit.error !== null && (
        <p className={styles.error} role="alert">
          No fit: {fit.error.message}
        </p>
      )}
      {twin !== undefined && (
        <section aria-label="Twin" className={styles.preview}>
          <p className={styles.hint}>
            The fields now hold the twin of {source} from {datesIn(twin.start)} to{' '}
            {datesIn(twin.end)} ({format(twin.source.days, 'count')} daily returns): its family,{' '}
            {label(twin.shape.distribution)}, has the lowest AIC. The twin’s column is one path of
            it as long as the range, with its layers; yearly figures use the synthetic calendar’s
            year (365.25 × 5 / 7 days), as the preview does.
          </p>
          <table className={styles.stats}>
            <thead>
              <tr>
                <th scope="col" />
                <th scope="col">{source}</th>
                <th scope="col">Twin</th>
              </tr>
            </thead>
            <tbody>
              {ROWS.map(([name, show]) => (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  <td>{show(twin.source)}</td>
                  <td>{show(twin.twin)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <table className={styles.stats}>
            <thead>
              <tr>
                <th scope="col">Family</th>
                <th scope="col">Shape</th>
                <th scope="col">AIC</th>
              </tr>
            </thead>
            <tbody>
              {twin.families.map((f) => (
                <tr key={f.distribution}>
                  <th scope="row">{label(f.distribution)}</th>
                  <td>
                    {f.df !== null
                      ? `ν ${format(f.df, 'number')}`
                      : f.skew !== null
                        ? `α ${format(f.skew, 'number')}`
                        : '—'}
                  </td>
                  <td>{f.aic === null ? 'cannot hold the days' : format(f.aic, 'number')}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <ul className={styles.hint}>
            {Object.entries(twin.methods).map(([name, method]) => (
              <li key={name}>
                {METHOD_NAMES[name] ?? name}: {method}
              </li>
            ))}
            {twin.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </section>
      )}
    </details>
  );
}

const METHOD_NAMES: Record<string, string> = {
  mean_pct: 'Mean',
  vol_pct: 'σ',
  memory: 'Memory φ',
  garch: 'GARCH α and β',
  distribution: 'Family',
  jumps: 'Jumps',
};
