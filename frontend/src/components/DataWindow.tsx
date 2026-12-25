import { useChartDataStore } from '../store/chartDataStore.ts';
import { barValues, outputValues, type BarValue } from './barValues.ts';
import { DataCursors } from './DataCursors.tsx';
import styles from './DataWindow.module.css';
import { formatBarTime } from './formatClock.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { formatChange } from './formatNumber.ts';
import { legendValues } from './legendValues.ts';

/** The cursors A and B, then every value of the bar under the crosshair (the last bar when it is
 *  off the chart). */
export function DataWindow() {
  const zone = useDisplayTimeZone();
  const data = useChartDataStore((s) => s.data);
  const hoverIndex = useChartDataStore((s) => s.hoverIndex);
  const values = data === null ? null : legendValues(data.bars, hoverIndex);
  if (data === null || values === null) {
    return <p className={styles.empty}>No bars loaded.</p>;
  }
  const index =
    hoverIndex !== null && hoverIndex < data.bars.length ? hoverIndex : data.bars.length - 1;
  const row = ({ label, color, at, text }: BarValue) => (
    <div key={label} className={styles.row}>
      <dt>{label}</dt>
      <dd style={{ color }}>{text(at(index))}</dd>
    </div>
  );
  const own = barValues(data);

  return (
    <div className={styles.window}>
      <DataCursors data={data} timeZone={zone} />
      <p className={styles.time}>{formatBarTime(values.time, zone, true)}</p>
      <dl className={styles.list}>
        {own.filter((v) => v.label !== 'Volume').map(row)}
        <div className={styles.row}>
          <dt>Change</dt>
          <dd>
            {values.change === null || values.changePct === null
              ? '—'
              : formatChange(values.change, values.changePct, data.decimals)}
          </dd>
        </div>
        {own.filter((v) => v.label === 'Volume').map(row)}
      </dl>
      {data.views.map((view) => (
        <section key={view.instance.uid} aria-label={view.label}>
          <h3 className={styles.heading}>{view.label}</h3>
          <dl className={styles.list}>{outputValues(view, data.decimals).map(row)}</dl>
        </section>
      ))}
    </div>
  );
}
