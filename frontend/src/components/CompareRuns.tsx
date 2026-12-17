import { useSavedRun, useSavedRuns } from '../api/savedRuns.ts';
import { errorText } from '../api/client.ts';
import panel from './BacktestPanel.module.css';
import { CompareChart } from './CompareChart.tsx';
import f from './ForecastPanel.module.css';
import { direction, format, inColor } from './formatNumber.ts';
import { COMPARE_ROWS, cumulative, difference, runDiff, runTitle } from './runDiff.ts';

/**
 * The results panel's Compare tab (XY2): two saved runs, as they were saved, of any symbols,
 * bars or capitals: both equities as a cumulative return on one time axis, the metrics with B − A,
 * and every setting that differs (the bars too, when the cache grew between them).
 */
export function CompareRuns({ pair, height }: { pair: readonly [number, number]; height: number }) {
  const a = useSavedRun(pair[0]);
  const b = useSavedRun(pair[1]);
  const listed = useSavedRuns().data ?? [];
  const failed = a.error ?? b.error;
  if (failed !== null) {
    return (
      <p className={panel.error} role="alert">
        Cannot compare: {errorText(failed)}
      </p>
    );
  }
  if (a.data === undefined || b.data === undefined) {
    return (
      <p className={f.note} role="status">
        Opening the two runs…
      </p>
    );
  }
  const [ra, rb] = [a.data, b.data];
  const curve = (r: typeof ra, label: string) => ({
    label,
    ...cumulative(r.result.time, r.result.equity, r.query.settings.capital),
  });
  const diff = runDiff(ra, rb);
  // Its name as listed now (kept and named since it was opened, too).
  const title = (r: typeof ra) => runTitle(listed.find((x) => x.id === r.row.id) ?? r.row);

  return (
    <>
      <CompareChart
        a={curve(ra, title(ra))}
        b={curve(rb, title(rb))}
        height={Math.max(height / 2, 160)}
      />
      <div className={panel.columns}>
        <table className={f.table} aria-label="Compared metrics">
          <thead>
            <tr>
              <th scope="col">Net of costs</th>
              <th scope="col">A</th>
              <th scope="col">B</th>
              <th scope="col">B − A</th>
            </tr>
          </thead>
          <tbody>
            {COMPARE_ROWS.map((row) => {
              const [va, vb] = [row.value(ra.result.strategy), row.value(rb.result.strategy)];
              const d = difference(va, vb);
              return (
                <tr key={row.label}>
                  <th scope="row">{row.label}</th>
                  <td>{format(va, row.kind)}</td>
                  <td>{format(vb, row.kind)}</td>
                  {row.plain ? (
                    <td>{format(d, row.kind, { signed: true })}</td>
                  ) : (
                    <td data-dir={direction(d)}>
                      {inColor(format(d, row.kind, { signed: true }))}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
        <table className={f.table} aria-label="Settings that differ">
          <thead>
            <tr>
              <th scope="col">Differs</th>
              <th scope="col">A</th>
              <th scope="col">B</th>
            </tr>
          </thead>
          <tbody>
            {diff.length === 0 ? (
              <tr>
                <td colSpan={3}>The same request on the same bars.</td>
              </tr>
            ) : (
              diff.map((d) => (
                <tr key={d.key}>
                  <th scope="row">{d.key}</th>
                  <td>{d.a}</td>
                  <td>{d.b}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
