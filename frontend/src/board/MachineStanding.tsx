import type { MachineStands } from '../api/board.ts';
import { format, plural } from '../components/formatNumber.ts';
import planner from '../planner/Planner.module.css';

/** Where a watcher's state machine stands at the last closed bar (LK14): the bars it has been in
 *  its state, what its time limit does, and what it remembers. */
export function MachineStanding({
  machine: { state, bars, left, after, remembered = [] },
  decimals,
}: {
  machine: MachineStands;
  decimals: number | undefined;
}) {
  if (state === null)
    return (
      <p className={planner.note}>
        Its state is not known yet: the bars read could have left it in more than one. It is known
        from the first bar on which every way it could have gone has come together, in Idle or in
        one state, and nothing fires before that.
      </p>
    );
  if (bars == null || left == null)
    return <p className={planner.note}>In Idle: it waits for a start.</p>;
  return (
    <>
      <p className={planner.note}>
        In {state}, entered {bars === 0 ? 'on the last closed bar' : `${plural(bars, 'bar')} ago`}.
        After {plural(left, 'more bar')} it goes to {after}.
        {bars === 0 && ' Its rows are read from the next bar on.'}
      </p>
      {remembered.length > 0 && (
        <table className={planner.table} aria-label="Remembered values">
          <thead>
            <tr>
              <th scope="col">Remembered</th>
              <th scope="col">Value</th>
            </tr>
          </thead>
          <tbody>
            {remembered.map((r) => (
              <tr key={r.name}>
                <th scope="row">@{r.name}</th>
                <td>
                  {r.price
                    ? format(r.value, 'price', decimals === undefined ? {} : { decimals })
                    : format(r.value, 'number')}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
