import { marketDay, type MarketBreadth, type MarketGroup } from '../api/markets.ts';
import { formatDay } from '../components/calendar.ts';
import styles from './Markets.module.css';

const percent = (v: number | null) => (v === null ? '—' : `${v.toFixed(0)}%`);
const day = (iso: string | null) => (iso === null ? '—' : formatDay(iso));

/**
 * Each market's breadth (G5-1): how many of its stocks rose and fell on its newest session (live
 * where streamed, `marketDay`), and the share above their 50- and 200-day averages at its last
 * close (`/sectors/breadth`'s numbers).
 */
export function BreadthCard({
  markets,
  groups,
}: {
  markets: readonly MarketBreadth[];
  groups: readonly MarketGroup[];
}) {
  const rows = markets.map((m) => {
    const { today, session, held } = marketDay(groups, m.name);
    return {
      ...m,
      session,
      held,
      up: today.filter((r) => (r.change ?? 0) > 0).length,
      down: today.filter((r) => (r.change ?? 0) < 0).length,
      counted: today.length,
    };
  });
  return (
    <section className={styles.card} aria-labelledby="markets-breadth">
      <div className={styles.cardHead}>
        <h2 id="markets-breadth" className={styles.title}>
          Breadth
        </h2>
      </div>
      <table className={styles.list} aria-label="Breadth by market">
        <thead>
          <tr>
            <th scope="col">Market</th>
            <th scope="col">Up</th>
            <th scope="col">Down</th>
            <th scope="col" title="Above the 50-day average">
              &gt; 50d
            </th>
            <th scope="col" title="Above the 200-day average">
              &gt; 200d
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.name}>
              <th scope="row">{m.name}</th>
              <td className={styles.up}>{m.up}</td>
              <td className={styles.down}>{m.down}</td>
              <td>{percent(m.above50)}</td>
              <td>{percent(m.above200)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.meta}>
        Up and down: the stocks priced on each market&apos;s newest session (
        {rows
          .map((m) => `${m.name} ${String(m.counted)} of ${String(m.held)}, ${day(m.session)}`)
          .join('; ')}
        ). Above the averages: at the close of{' '}
        {[...new Set(rows.map((m) => day(m.day)))].join(' and ')}.
      </p>
    </section>
  );
}
