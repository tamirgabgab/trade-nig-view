import type { Day } from '../api/day.ts';
import { Card } from '../components/Card.tsx';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { openOnChart } from '../components/openOnChart.ts';
import { symbolName } from '../components/symbolName.ts';
import { Row } from '../today/Row.tsx';
import today from '../today/Today.module.css';
import styles from './Day.module.css';

const percent = (value: number) => format(value, 'percent', { signed: true });

function Moves({ moves, day }: { moves: Day['movers']; day: string }) {
  return (
    <ul className={today.rows}>
      {moves.map((m) => (
        <Row
          key={m.symbol}
          title={`Open ${symbolName(m.symbol)} on the chart at this day`}
          symbol={m.symbol}
          go={() => {
            openOnChart(m.symbol, day);
          }}
        >
          <span className={today.main}>{symbolName(m.symbol)}</span>
          <span className={today.change}>
            <Gain value={m.change_pct} text={percent(m.change_pct)} />
          </span>
        </Row>
      ))}
    </ul>
  );
}

/** The day's sessions, the indexes and the largest moves of today's watchlists (WV6). */
export function DayMarket({ data }: { data: Day }) {
  return (
    <Card title="The market" className={today.block}>
      <p className={styles.note}>
        {data.markets.map((m) => `${m.name} ${m.open ? 'was open' : 'was closed'}`).join(', ')}.
      </p>
      <Moves moves={data.indexes} day={data.day} />
      {data.movers.length > 0 && (
        <>
          <h3 className={styles.sub}>Largest moves</h3>
          <Moves moves={data.movers} day={data.day} />
        </>
      )}
      {data.watched > 0 && (
        <p className={styles.note}>
          Of the symbols in your watchlists today, {format(data.with_bar, 'count')} of{' '}
          {format(data.watched, 'count')} have a close of this day. Each against the close before
          it.
        </p>
      )}
    </Card>
  );
}
