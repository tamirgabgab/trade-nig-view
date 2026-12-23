import { errorText } from '../api/client.ts';
import { unitsNumber } from '../agents/ticketText.ts';
import { useDayEntries, useDayEntryActions } from '../api/tradeSize.ts';
import { Button } from './Button.tsx';
import styles from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { format } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

/**
 * Today's entries (DT5, ADR 0126): the trades you said you took, by hand. The check counts them in
 * the day's risk, its trades and its duplicates; ChartLab sends no order anywhere.
 */
export function DayEntriesList({ day }: { day: string | null }) {
  const zone = useDisplayTimeZone();
  const entries = useDayEntries();
  const { remove } = useDayEntryActions();
  const today = (entries.data ?? []).filter((e) => day === null || e.day === day);
  return (
    <section className={styles.section} aria-label="Today's entries">
      <h3 className={styles.heading}>Today’s entries</h3>
      {entries.isError ? (
        <p className={styles.empty} role="alert">
          No list: {errorText(entries.error)}
        </p>
      ) : today.length === 0 ? (
        <p className={styles.summary}>
          None yet. Add a ticket that passed once you have taken it (on paper): the check then
          counts it in today’s risk, trades and duplicates.
        </p>
      ) : (
        <table className={styles.table} aria-label="Today's entries">
          <thead>
            <tr>
              <th scope="col">Symbol</th>
              <th scope="col">Side</th>
              <th scope="col">Units</th>
              <th scope="col">At the stop</th>
              <th scope="col">Added</th>
              <th scope="col">
                <span className="visually-hidden">Remove</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {today.map((e) => (
              <tr key={e.id}>
                <th scope="row">{symbolName(e.symbol)}</th>
                <td>{e.side === 'long' ? 'Long' : 'Short'}</td>
                <td>{unitsNumber(e.units)}</td>
                <td>{format(-e.units * Math.abs(e.entry - e.stop), 'money')}</td>
                <td>{formatBarTime(e.time, zone)}</td>
                <td>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Remove ${symbolName(e.symbol)} from today's entries`}
                    disabled={remove.isPending}
                    onClick={() => {
                      remove.mutate(e.id);
                    }}
                  >
                    Remove
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
