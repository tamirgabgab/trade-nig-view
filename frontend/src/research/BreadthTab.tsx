import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useBreadth } from '../api/sectors.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { GroupSelect } from './GroupSelect.tsx';
import { LineChart } from './LineChart.tsx';
import styles from './Research.module.css';
import { Survivorship } from './Survivorship.tsx';
import { datesIn } from '../components/calendar.ts';

const RANGES = [1, 2, 3];
const percent = (v: number | null) => (v === null ? '—' : `${v.toFixed(0)}%`);

/**
 * Breadth (E3, ADR 0068): the share of a group's members above their own 50- and 200-day
 * averages, and their advance/decline line. The members are today's leading stocks, so the view
 * always carries the survivorship warning and points to the sector ETFs.
 */
export function BreadthTab({ onEtfs }: { onEtfs: () => void }) {
  const [group, setGroup] = useState('');
  const [years, setYears] = useState(1);
  const query = useBreadth(group, years);
  const data = query.data;
  const last = (data?.time.length ?? 0) - 1;

  return (
    <>
      <div className={styles.bar}>
        <GroupSelect
          label="Members of"
          all="Every US sector (all the stocks)"
          value={group}
          onChange={setGroup}
        />
        <div className={styles.group} role="group" aria-label="Range">
          {RANGES.map((n) => (
            <button
              key={n}
              type="button"
              className={styles.choice}
              aria-pressed={years === n}
              onClick={() => {
                setYears(n);
              }}
            >
              {n}Y
            </button>
          ))}
        </div>
      </div>
      <div className={styles.page}>
        <Survivorship onEtfs={onEtfs} />
        {query.isError && (
          <p className={styles.error} role="alert">
            {errorText(query.error)}
          </p>
        )}
        {data !== undefined && (
          <>
            {data.missing.length > 0 && (
              <p className={styles.note} role="status">
                Still downloading: {data.missing.join(', ')}.
              </p>
            )}
            {data.failed.length > 0 && (
              <p className={styles.error} role="alert">
                No daily bars could be loaded for {data.failed.join(', ')}.
              </p>
            )}
            <p className={styles.note} role="status">
              {last < 0
                ? 'No member has bars in this range.'
                : `${String(data.members)} members on ${datesIn(data.time[last] ?? '')}: ` +
                  `${percent(data.above50[last] ?? null)} above their 50-day average (of ${String(data.counted50)} that have one) and ` +
                  `${percent(data.above200[last] ?? null)} above their 200-day average (of ${String(data.counted200)}).`}
              {data.members > 0 &&
                data.members < 10 &&
                ` With ${String(data.members)} members a share moves in steps of ${(100 / data.members).toFixed(0)} points.`}
            </p>
            {last >= 0 && (
              <>
                <LineChart
                  time={data.time}
                  lines={[
                    { name: '50d', values: data.above50 },
                    { name: '200d', values: data.above200 },
                  ]}
                  level={50}
                  domain={[0, 100]}
                  label={`Percent of members above their 50-day and 200-day averages, ${datesIn(data.time[0] ?? '')} to ${datesIn(data.time[last] ?? '')}: ${percent(data.above50[last] ?? null)} and ${percent(data.above200[last] ?? null)} at the end`}
                  readout={(k) =>
                    `${datesIn(data.time[k] ?? '')} · above the 50-day average ${percent(data.above50[k] ?? null)} (solid) · above the 200-day ${percent(data.above200[k] ?? null)} (dashed)`
                  }
                />
                <LineChart
                  time={data.time}
                  lines={[{ name: 'A/D', values: data.advanceDecline }]}
                  level={0}
                  height={200}
                  label={`Advance/decline line from ${datesIn(data.time[0] ?? '')}: ${String(data.advanceDecline[last] ?? 0)} on ${datesIn(data.time[last] ?? '')}`}
                  readout={(k) =>
                    `${datesIn(data.time[k] ?? '')} · advance/decline line ${String(data.advanceDecline[k] ?? 0)} (members up less members down, summed from ${datesIn(data.time[0] ?? '')})`
                  }
                />
              </>
            )}
            <p className={styles.note}>
              On closes (the price, not the dividend-adjusted one), on the days at least half of the
              members traded. A member counts on a day it has a bar and the average: one listed
              later joins when it has 50 or 200 bars. Explained, with the formulas, in{' '}
              <LearnLink target="market-breadth">Market breadth</LearnLink>.
            </p>
          </>
        )}
      </div>
    </>
  );
}
