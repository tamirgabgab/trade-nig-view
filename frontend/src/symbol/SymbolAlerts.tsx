import { useAlerts, type Alert } from '../api/alerts.ts';
import type { SymbolPageData, SymbolPageQuery } from '../api/symbolPage.ts';
import { stateText } from '../board/boardView.ts';
import { alertStatus, watching } from '../components/alertText.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { localDate } from '../components/formatClock.ts';
import { amountsIn, format } from '../components/formatNumber.ts';
import { goToLink } from '../components/goToLink.ts';
import { openSide } from '../components/openSide.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import day from '../day/Day.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Row } from '../today/Row.tsx';
import today from '../today/Today.module.css';
import { FirstRows } from './FirstRows.tsx';

/** The symbol's own alerts and watchers, the active ones first, then the watchers of a list or a
 *  universe that cover it: those are every symbol's, so they are only shown here. */
function Watching({
  symbol,
  alerts,
  watched,
}: {
  symbol: string;
  alerts: readonly Alert[];
  /** undefined: not known. */
  watched: SymbolPageData['watched'] | undefined;
}) {
  const ui = useUiStore.getState;
  const own = alerts
    .filter((a) => a.symbol === symbol)
    .sort((a, b) => Number(b.active) - Number(a.active));
  const rows = [
    ...own.map((a) => {
      const stands = watched?.find((w) => w.alert_id === a.id);
      return (
        <Row
          key={a.id}
          title={a.kind === 'watcher' ? 'Open it in the Alerts tab' : 'Open the Alerts tab'}
          go={() => {
            if (onPhone()) openSide('alerts');
            else if (a.kind === 'watcher') ui().openRow({ place: 'watcher', id: a.id });
            else goToLink({ symbol, tab: 'alerts' });
          }}
          more={
            <p className={day.under}>
              {alertStatus(a)}
              {a.kind === 'watcher' && ` · ${watching(a) ?? ''}`}
              {stands !== undefined && ` · ${stateText(stands)}`}
            </p>
          }
        >
          <span className={today.main}>{amountsIn(a.title)}</span>
        </Row>
      );
    }),
    ...(watched ?? [])
      .filter((w) => !own.some((a) => a.id === w.alert_id))
      .map((w) => {
        const alert = alerts.find((a) => a.id === w.alert_id);
        return (
          <Row
            key={w.key}
            title="Open the watch board"
            go={() => {
              ui().setView('board');
            }}
            more={
              <p className={day.under}>
                {alert !== undefined && `${watching(alert) ?? ''} · `}
                {stateText(w)}
              </p>
            }
          >
            <span className={today.main}>{amountsIn(w.title)}</span>
          </Row>
        );
      }),
  ];
  return rows.length === 0 ? (
    watched !== undefined && <p className={day.note}>No alert and no watcher.</p>
  ) : (
    <FirstRows rows={rows} what="alerts and watchers" />
  );
}

/** What fired on the symbol, as the notification centre kept it. */
function Fired({ page }: { page: SymbolPageData }) {
  const zone = useDisplayTimeZone();
  const from = page.kept_from === null ? null : formatDay(localDate(page.kept_from, zone));
  return (
    <>
      <h3 className={day.sub}>
        What fired{page.fired_count > 0 && ` · ${format(page.fired_count, 'count')}`}
      </h3>
      {page.fired.length > 0 && (
        <FirstRows
          what="that fired"
          rows={page.fired.map((m) => (
            <Row
              key={m.id}
              title={amountsIn(m.body || m.title)}
              go={() => {
                if (m.link) goToLink(m.link);
              }}
            >
              <span className={today.main}>{amountsIn(m.title)}</span>
              <EventTime time={m.created} />
            </Row>
          ))}
        />
      )}
      <p className={day.note}>
        {page.fired.length === 0 && 'Nothing. '}
        {from === null
          ? 'The notification centre holds no message yet.'
          : `The notification centre keeps messages from ${from}.`}
        {page.fired.length < page.fired_count &&
          ` The newest ${format(page.fired.length, 'count')} are listed.`}
      </p>
    </>
  );
}

/** What watches the symbol now, and what fired on it. */
export function SymbolAlerts({ symbol, page }: { symbol: string; page: SymbolPageQuery }) {
  const alerts = useAlerts();
  return (
    <Card
      title="Alerts and watchers"
      actions={
        <Button
          data-edits=""
          size="sm"
          onClick={() => {
            useUiStore.getState().openModal('alert', symbol);
          }}
        >
          Create alert
        </Button>
      }
    >
      <Failed error={alerts.error} what="The alerts could not be read" />
      {alerts.data !== undefined && (
        <Watching symbol={symbol} alerts={alerts.data.alerts} watched={page.data?.watched} />
      )}
      <Failed error={page.error} what="The lists’ watchers and what fired could not be read" />
      {page.data !== undefined && <Fired page={page.data} />}
      {(alerts.isPending || page.isPending) && <Skeleton label="Reading the alerts…" />}
    </Card>
  );
}
