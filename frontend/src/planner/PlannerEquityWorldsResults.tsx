import { useState } from 'react';

import { PlannerStory } from './PlannerStory.tsx';
import { equityWorldsStory } from './plannerSentence.ts';
import type { EquityWay, EquityWorlds } from '../api/planner.ts';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { Notice } from '../components/Notice.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import styles from './Planner.module.css';
import { PlannerBandChart, type BandPoint } from './PlannerBandChart.tsx';
import { PlannerCards, type PlannerCard } from './PlannerCards.tsx';
import { PlannerHistogram } from './PlannerHistogram.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { PlannerTable } from './PlannerTable.tsx';
import { percent, shekels } from './plannerFormat.ts';

type Values = 'real' | 'nominal';
const VALUES: readonly (readonly [Values, string])[] = [
  ['real', 'Real (today’s shekels)'],
  ['nominal', 'Nominal'],
];
const WAYS = [
  ['hold', 'Hold'],
  ['diversify', 'Diversify'],
] as const;

type Bands = EquityWay['wealth'];
const points = (years: number[], b: Bands): BandPoint[] =>
  years.map((year, i) => ({
    year,
    value: b.p50[i] ?? 0,
    bands: [
      [b.p10[i] ?? 0, b.p90[i] ?? 0],
      [b.p25[i] ?? 0, b.p75[i] ?? 0],
    ],
  }));

/** Hold against diversify over every realization: the bands, the end values and the model. */
export function PlannerEquityWorldsResults({
  result,
  run,
}: {
  result: EquityWorlds;
  /** Counts the results shown, so the histogram's handles start again on a new one. */
  run: number;
}) {
  // Settings › Equity (DEF9): Real or Nominal first, and the concentration line (null: Off), a
  // single stock's share often kept under.
  const [values, setValues] = useState<Values>(() => useSettingsStore.getState().equity.values);
  const line = useSettingsStore((s) => s.equity.concentration_pct);
  const limit = line === null ? null : line / 100;
  const real = values === 'real';
  const wealth = (way: EquityWay) => (real ? way.wealth_real : way.wealth);
  const stats = (way: EquityWay) => (real ? way.stats_real : way.stats);
  const top = Math.max(...WAYS.flatMap(([key]) => wealth(result[key]).p90), 1) * 1.06;
  const history = result.mode === 'history';
  const cards: PlannerCard[] = [
    [
      'Diversify ended above hold',
      percent(real ? result.won_real : result.won),
      `In ${format(result.count, 'count')} ${history ? 'starts' : 'worlds'}, after ${format(result.years.length, 'count')} years`,
    ],
    ...WAYS.map(([key, name]): PlannerCard => [
      `Median end, ${name.toLowerCase()}`,
      shekels(stats(result[key]).median),
      `P10 ${shekels(stats(result[key]).p10)}, P90 ${shekels(stats(result[key]).p90)}`,
    ]),
    [
      'History',
      `${datesIn(result.history_from)} to ${datesIn(result.history_to)}`,
      history
        ? `Starts from ${datesIn(result.first_start ?? '')} to ${datesIn(result.last_start ?? '')}`
        : `Drawn from ${datesIn(result.splice ?? '')} on`,
    ],
  ];
  const model = result.model;
  return (
    <>
      <h2 className={styles.heading}>
        {history
          ? `Every start of history: ${format(result.count, 'count')} starts`
          : `Simulation: ${format(result.count, 'count')} worlds, ${result.method === 'bootstrap' ? 'block bootstrap' : 'a model'}`}
      </h2>
      <PlannerStory
        tab="equity"
        sentence={equityWorldsStory(result, real)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      {!result.verified && (
        <Notice>Not verified: the tax rules are copied from their sources, unchecked (ES7).</Notice>
      )}
      <div className={styles.grid}>
        <PlannerSelect label="Values" value={values} options={VALUES} onChange={setValues} />
      </div>
      <h2 className={styles.heading}>Wealth, net of tax if everything were sold</h2>
      <div className={styles.grid}>
        {WAYS.map(([key, name]) => (
          <PlannerBandChart
            key={key}
            label={`${name}: wealth`}
            points={points(result.years, wealth(result[key]))}
            top={top}
            format={shekels}
            legend={[`${name}, median`, 'P10 to P90', 'P25 to P75']}
          />
        ))}
      </div>
      <PlannerCards cards={cards} />
      <h2 className={styles.heading}>Concentration in the employer’s stock</h2>
      <div className={styles.grid}>
        {WAYS.map(([key, name]) => (
          <PlannerBandChart
            key={key}
            label={`${name}: concentration`}
            points={points(result.years, result[key].concentration)}
            top={1}
            format={(v) => format(v, 'fraction')}
            legend={[`${name}, median`, 'P10 to P90', 'P25 to P75']}
            reference={
              limit === null
                ? undefined
                : { value: limit, label: `${format(limit, 'fraction')} of the wealth` }
            }
          />
        ))}
      </div>
      <p className={styles.note}>
        The concentration is the unsold shares’ value over everything: the shares, the index
        holding, the plan’s cash and the other savings, all before tax.
      </p>
      <h2 className={styles.heading}>The end values</h2>
      <PlannerHistogram
        key={`${values}:${String(run)}`}
        samples={
          real
            ? [result.hold.end_real, result.diversify.end_real]
            : [result.hold.end, result.diversify.end]
        }
        names={['Hold', 'Diversify']}
        measure={real ? 'end value, real' : 'end value'}
        format={shekels}
        step={1000}
      />
      <PlannerTable
        label="End values"
        columns={[
          ['', ([label]) => label],
          ...WAYS.map(
            ([key, name]): [string, (row: [string, keyof EquityWay['stats']]) => string] => [
              name,
              ([, field]) => shekels(stats(result[key])[field]),
            ],
          ),
        ]}
        rows={[
          ['Median', 'median'],
          ['Mean', 'mean'],
          ['P10', 'p10'],
          ['P90', 'p90'],
        ]}
      />
      {model !== null && (
        <>
          <h2 className={styles.heading}>The model, a year</h2>
          <PlannerTable
            label="The model"
            scroll
            columns={[
              ['Series', (i) => model.series[i] ?? ''],
              ['Mean growth', (i) => format((model.mean_pct[i] ?? 0) / 100, 'fraction')],
              ['Volatility', (i) => format((model.sd_pct[i] ?? 0) / 100, 'fraction')],
              ...model.series.map((name, j): [string, (i: number) => string] => [
                `ρ ${name}`,
                (i) => format(model.correlation[i]?.[j] ?? 0, 'ratio'),
              ]),
            ]}
            rows={model.series.map((_, i) => i)}
          />
          <p className={styles.note}>
            The stock’s mean growth is the index’s unless one is typed: a stock that won does not
            keep winning by construction. Its volatility and its correlations are its history’s.
          </p>
        </>
      )}
    </>
  );
}
