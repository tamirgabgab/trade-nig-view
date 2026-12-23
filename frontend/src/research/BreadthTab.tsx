import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useBreadth } from '../api/sectors.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { GroupSelect } from './GroupSelect.tsx';
import { LineChart } from './LineChart.tsx';
import styles from './Research.module.css';
import { Survivorship } from './Survivorship.tsx';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { symbolName } from '../components/symbolName.ts';

const RANGES = [1, 2, 3];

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
        <SegmentedControl
          label="Range"
          options={RANGES.map((n) => ({ value: String(n), label: `${String(n)}Y` }))}
          value={String(years)}
          onChange={(n) => {
            setYears(Number(n));
          }}
        />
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
                Still downloading: {data.missing.map(symbolName).join(', ')}.
              </p>
            )}
            {data.failed.length > 0 && (
              <p className={styles.error} role="alert">
                No daily bars could be loaded for {data.failed.map(symbolName).join(', ')}.
              </p>
            )}
            <p className={styles.note} role="status">
              {last < 0
                ? 'No member has bars in this range.'
                : `${String(data.members)} members on ${datesIn(data.time[last] ?? '')}: ` +
                  `${format(data.above50[last], 'percent')} above their 50-day average (of ${String(data.counted50)} that have one) and ` +
                  `${format(data.above200[last], 'percent')} above their 200-day average (of ${String(data.counted200)}).`}
              {data.members > 0 &&
                data.members < 10 &&
                ` With ${String(data.members)} members a share moves in steps of ${format(100 / data.members, 'number')} points.`}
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
                  title="Members above their averages"
                  label={`Percent of members above their 50-day and 200-day averages, ${datesIn(data.time[0] ?? '')} to ${datesIn(data.time[last] ?? '')}: ${format(data.above50[last], 'percent')} and ${format(data.above200[last], 'percent')} at the end`}
                  readout={(k) =>
                    `${datesIn(data.time[k] ?? '')} · above the 50-day average ${format(data.above50[k], 'percent')} (solid) · above the 200-day ${format(data.above200[k], 'percent')} (dashed)`
                  }
                />
                <LineChart
                  time={data.time}
                  lines={[{ name: 'A/D', values: data.advanceDecline }]}
                  level={0}
                  height={200}
                  title="Advance/decline line"
                  label={`Advance/decline line from ${datesIn(data.time[0] ?? '')}: ${String(data.advanceDecline[last] ?? 0)} on ${datesIn(data.time[last] ?? '')}`}
                  readout={(k) =>
                    `${datesIn(data.time[k] ?? '')} · advance/decline line ${String(data.advanceDecline[k] ?? 0)} (members up less members down, summed from ${datesIn(data.time[0] ?? '')})`
                  }
                />
              </>
            )}
            <p className={styles.note}>
              On price closes, not dividend-adjusted ones, on the days at least half the members
              traded. A member counts on days it has a bar and the average, so one listed later
              joins at 50 or 200 bars. Explained, with the formulas, in{' '}
              <LearnLink target="market-breadth">Market breadth</LearnLink>.
            </p>
          </>
        )}
      </div>
    </>
  );
}
