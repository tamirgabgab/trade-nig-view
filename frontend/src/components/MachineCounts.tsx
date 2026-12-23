import type { Coverage } from '../api/machine.ts';
import forecast from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { format, plural } from './formatNumber.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

const count = (n: number) => format(n, 'count');

/** How often a machine reached each of its states and for how long it stayed (LK15), with whose
 *  bars were counted, and from when to when. */
export function MachineCounts({
  coverage: { first, last, bars, unknown, states },
  of,
  several = false,
}: {
  coverage: Coverage;
  /** Whose bars: a symbol, or several of them. */
  of: string;
  several?: boolean;
}) {
  const zone = useDisplayTimeZone();
  if (first == null || last == null)
    return <p className={forecast.note}>No closed bars to count on {of}.</p>;
  const known = bars - unknown;
  return (
    <>
      <p className={forecast.note}>
        {`Counted on ${of}: ${plural(bars, 'closed bar')}, ${formatBarTime(first, zone)} to ${formatBarTime(last, zone)}.`}
        {unknown > 0 && ` On ${count(unknown)} of them its state is not known yet.`}
      </p>
      <div className={forecast.scroll}>
        <table className={forecast.table} aria-label={`How often each state was reached on ${of}`}>
          <thead>
            <tr>
              <th scope="col">State</th>
              <th scope="col" title="Times it was entered; Idle: times it was gone back to">
                Entered
              </th>
              <th scope="col" title="The share of the bars it was in it">
                In it
              </th>
              <th scope="col" title="The median of its stays that ended, in bars">
                Stay, bars
              </th>
              <th scope="col" title="The longest of them, in bars">
                Longest
              </th>
              {several && (
                <th scope="col" title="Symbols that are in it at their last closed bar">
                  In it now
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {states.map((s) => (
              <tr key={s.name}>
                <th scope="row">{s.name}</th>
                <td>{count(s.entries)}</td>
                <td>{format(known === 0 ? null : s.bars / known, 'fraction')}</td>
                <td>{format(s.stay, 'number')}</td>
                <td>{format(s.longest, 'count')}</td>
                {several && <td>{count(s.here)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
