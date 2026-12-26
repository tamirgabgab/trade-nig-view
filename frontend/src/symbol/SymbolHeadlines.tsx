import type { SymbolInfo } from '../api/market.ts';
import { hasNews, useNews } from '../api/news.ts';
import { Button } from '../components/Button.tsx';
import { Card } from '../components/Card.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { goToLink } from '../components/goToLink.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import day from '../day/Day.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import today from '../today/Today.module.css';
import { FirstRows } from './FirstRows.tsx';

/** The News tab's list on daily bars, the newest first; it does not mark them as seen there. */
export function SymbolHeadlines({ info }: { info: SymbolInfo }) {
  const { symbol } = info;
  const offered = hasNews(info);
  const { data, error } = useNews(
    offered ? { symbol, interval: '1D', origin: null, at: null, extended: false } : null,
  );
  const headlines = data?.bars.flatMap((b) => b.headlines) ?? [];
  return (
    <Card
      title="Headlines"
      actions={
        offered && (
          <Button
            size="sm"
            onClick={() => {
              goToLink({ symbol, tab: 'news' });
            }}
          >
            Open the News tab
          </Button>
        )
      }
    >
      <Failed error={error} what="The headlines could not be read" />
      {!offered || (data?.offered === false && headlines.length === 0) ? (
        <p className={day.note}>
          Headlines are offered for US stocks and ETFs, with Alpaca’s keys.
        </p>
      ) : data === undefined ? (
        error === null && <Skeleton label="Reading the headlines…" />
      ) : headlines.length === 0 ? (
        <p className={day.note}>
          {data.since === null ? 'Not downloaded yet.' : 'None on its newest days.'}
        </p>
      ) : (
        <>
          <FirstRows
            what="headlines"
            rows={headlines.map((h) => (
              <li key={h.id} className={day.headline}>
                {h.url === '' ? (
                  <span dir="auto">{h.headline}</span>
                ) : (
                  <a href={h.url} target="_blank" rel="noopener noreferrer" dir="auto">
                    {h.headline}
                  </a>
                )}{' '}
                <span className={today.muted}>
                  {h.source}, <EventTime time={h.time} />
                </span>
              </li>
            ))}
          />
          <p className={day.note}>
            Those of its newest days with headlines, as the News tab lists them.
          </p>
        </>
      )}
    </Card>
  );
}
