import type { SymbolInfo } from '../api/market.ts';
import { eventText } from '../calendar/events.ts';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { useSymbolEvents } from '../components/useSymbolEvents.ts';
import day from '../day/Day.module.css';
import { useUiStore } from '../store/uiStore.ts';
import { Row } from '../today/Row.tsx';
import today from '../today/Today.module.css';
import { FirstRows } from './FirstRows.tsx';

/** Its known events of the next three months, the nearest first. */
export function SymbolEvents({ info }: { info: SymbolInfo }) {
  const { events, none } = useSymbolEvents(info);
  return (
    <Card title="Events">
      {events.length === 0 ? (
        <p className={day.note}>{none}</p>
      ) : (
        <FirstRows
          what="events"
          rows={events.map((e) => (
            <Row
              key={`${e.kind}-${e.date}`}
              title="Open its month in the calendar"
              go={() => {
                useUiStore.getState().openRow({ place: 'calendar', id: e.date.slice(0, 7) });
              }}
            >
              <span>{formatDay(e.date)}</span>
              <span className={today.main}>{eventText(e)}</span>
            </Row>
          ))}
        />
      )}
    </Card>
  );
}
