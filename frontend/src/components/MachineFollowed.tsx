import { useState } from 'react';

import type { Followed } from '../api/machine.ts';
import { pct, range, rate, stat } from '../research/studyText.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import forecast from './ForecastPanel.module.css';
import { format, plural } from './formatNumber.ts';
import { MachineCounts } from './MachineCounts.tsx';
import { symbolName } from './symbolName.ts';

const count = (n: number) => format(n, 'count');

/** What followed each state of a machine (LK15), as the Event study says it: the mean return after
 *  its entries, net of costs, beside every other bar's, with the number of cases; none where they
 *  are too few. */
export function MachineFollowed({ found, of }: { found: Followed; of: string }) {
  const preferred = useSettingsStore((s) => s.quant.event_horizon);
  const [picked, setPicked] = useState<number | null>(null);
  const horizons = found.states[0]?.horizons.map((h) => h.horizon) ?? [];
  const horizon =
    [picked, preferred].find((h) => h !== null && horizons.includes(h)) ?? horizons[0];
  const several = found.set_size > 1;
  return (
    <>
      {several && <MachineCounts coverage={found.coverage} of={of} several />}
      <label className={forecast.field}>
        After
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
      <div className={forecast.scroll}>
        <table className={forecast.table} aria-label={`What followed each state on ${of}`}>
          <thead>
            <tr>
              <th scope="col">State</th>
              <th
                scope="col"
                title="Entries counted: none whose bars overlap the one before, nor an intraday one in its session’s last 15 minutes"
              >
                Cases
              </th>
              <th scope="col" title="The mean return after costs">
                Mean net
              </th>
              <th scope="col" title="The share of them above zero">
                Hit rate
              </th>
              <th scope="col" title="The mean return after every bar an entry could follow">
                All bars
              </th>
              <th scope="col" title="The mean less all bars’, with its 95 % range">
                Edge
              </th>
              <th scope="col" title="The false discovery rate over every number measured here">
                q
              </th>
            </tr>
          </thead>
          <tbody>
            {found.states.map((s) => {
              const h = s.horizons.find((x) => x.horizon === horizon);
              if (h === undefined) return null;
              return (
                <tr key={s.name}>
                  <th scope="row">{s.name}</th>
                  <td>{count(h.n)}</td>
                  {h.too_few ? (
                    <td colSpan={5}>
                      {`Too few: ${count(found.minimum)} are needed (Settings › Quant)`}
                    </td>
                  ) : (
                    <>
                      <td>{pct(h.mean_net)}</td>
                      <td>{rate(h.hit_rate)}</td>
                      <td>{pct(h.baseline_mean)}</td>
                      <td>{`${pct(h.edge)}${range(h.edge_ci)}`}</td>
                      <td data-digits>
                        {h.significant ? `${stat(h.q)} (significant)` : stat(h.q)}
                      </td>
                    </>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className={forecast.note}>
        {`${plural(found.tried, 'condition')} tried on this set so far, these ones too: the more are tried, the more look good by luck. Costs: ${found.costs}.`}
      </p>
      {several && (
        <p className={forecast.note}>
          {`${count(found.studied)} of ${plural(found.set_size, 'symbol')} counted`}
          {found.left_out.length === 0
            ? '. '
            : `; left out ${found.left_out.map((l) => `${symbolName(l.symbol)}: ${l.reason}`).join('; ')}. `}
          {found.survivorship}
        </p>
      )}
    </>
  );
}
