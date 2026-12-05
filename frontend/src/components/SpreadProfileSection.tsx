import { type SpreadCell, useSpreadProfile } from '../api/spread.ts';
import styles from './DataQualityPanel.module.css';
import { format } from './formatNumber.ts';

const OPEN_MINUTES = 9 * 60 + 30;

/** "09:35" for a slot of 300 s (New York, from 09:30; a coin's from midnight UTC). */
function slotTime(slot: number, utc: boolean): string {
  const minutes = (utc ? 0 : OPEN_MINUTES) + Math.floor(slot / 60);
  return `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
}

const fixed = (x: number | null) => format(x, 'number');

interface Row {
  name: string;
  cell: SpreadCell;
}

/** One table of the section (a plain function: the file's one component is the section). */
function profileTable(label: string, first: string, rows: Row[]) {
  if (rows.length === 0) return null;
  return (
    <table className={styles.table} aria-label={label}>
      <thead>
        <tr>
          {[first, 'Quoted c', 'bps', 'Paid c', 'bps', 'n'].map((h, k) => (
            <th key={k} scope="col">
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(({ name, cell }) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            <td>{fixed(cell.quotedCents)}</td>
            <td>{fixed(cell.quotedBps)}</td>
            <td>{fixed(cell.paidCents)}</td>
            <td>{fixed(cell.paidBps)}</td>
            <td>{format(cell.n, 'count')}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * The spread by time of day (A2b, ADR 0055): samples of past sessions, filled in the background
 * once the spread pane is turned on for the symbol. Shown for symbols with Alpaca's quotes only.
 */
export function SpreadProfileSection({ symbol }: { symbol: string }) {
  const profile = useSpreadProfile(symbol);
  const p = profile.data;
  if (p === undefined) return null;
  const state = p.running ? 'sampling' : p.queued ? 'queued' : null;
  return (
    <section aria-label="Spread by time of day">
      <h3 className={styles.heading}>Spread by time of day</h3>
      <p className={styles.note}>
        {p.done} of {p.planned} samples of {p.spanS} s (the last {p.recentDays}{' '}
        {p.utc ? 'UTC days and one a quarter since 2021' : 'sessions and one a quarter since 2016'})
        {state === null ? '' : `, ${state}`}
        {p.error !== null && `; stopped: ${p.error}`}
        {p.done === 0 && state === null && '. Turn on SPR on a chart to the second to sample it.'}
      </p>
      {profileTable(
        'Spread by time of day, recent sessions',
        p.utc ? 'UTC' : 'New York',
        p.bySlot.map((row) => ({ name: slotTime(row.slot, p.utc), cell: row })),
      )}
      {profileTable(
        'Spread by year',
        'Year',
        p.byYear.map((row) => ({ name: String(row.year), cell: row })),
      )}
      {(p.bySlot.length > 0 || p.byYear.length > 0) && (
        <p className={styles.note}>
          Medians: quoted is the time-weighted spread, paid is 2|price − mid| of the trades; cents
          at each day&apos;s own prices (before later splits), bps of the mid.
        </p>
      )}
    </section>
  );
}
