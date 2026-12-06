import { useEffect, useState } from 'react';

import { extendedHoursOn, isSecondInterval } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { useMarkSeen, useNews, useNewsStudy, type NewsBar } from '../api/news.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useNewsStore } from '../store/newsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Badge } from './Badge.tsx';
import { formatDay } from './calendar.ts';
import { EarningsDateForm } from './EarningsDateForm.tsx';
import { Fold } from './Fold.tsx';
import { EventTime } from './EventTime.tsx';
import { formatBarTime } from './formatClock.ts';
import panel from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { f2 } from './formatStats.ts';
import { LearnLink } from './LearnLink.tsx';
import styles from './NewsPanel.module.css';
import { NewsStudyTable } from './NewsStudyTable.tsx';
import { isMoving, isNew, moveText } from './newsView.ts';
import { Skeleton } from './Skeleton.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { useNow } from './useNow.ts';
import { VerdictCard } from './VerdictCard.tsx';
import { newsVerdict } from './verdicts.ts';

const DAY_S = 86_400;

const newestOf = (bars: readonly NewsBar[]) =>
  Math.max(0, ...bars.flatMap((b) => b.headlines.map((h) => h.time)));

/** What the tab showed when it opened on a symbol: the newest headline seen before, and now. */
interface Look {
  symbol: string;
  seen: number | null;
  newest: number;
}

/**
 * The News tab (E9, ADR 0080): what the price did around the symbol's unusual news days (the event
 * study, on its verdict card), then its headlines by bar, newest first, or the bar a click on the
 * chart picked. In a replay only what came out by the cursor. DT8 (ADR 0128): each headline's
 * tags, New since the tab last opened on the symbol, its day's move from yesterday's close with
 * MOVING, and a stock's next earnings date. A headline is information, not a recommendation.
 */
export function NewsPanel() {
  const zone = useDisplayTimeZone();
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const cursor = useReplayStore((s) => s.cursor);
  const pick = useNewsStore((s) => s.pick);
  const setPick = useNewsStore((s) => s.setPick);
  const origin = replaying && cursor !== null ? barSeconds(cursor) : null;
  const picked = pick?.symbol === symbol && pick.interval === interval ? pick.time : null;
  const extendedSetting = useChartStore((s) => s.extended);
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const seconds = isSecondInterval(interval);
  const news = useNews(
    seconds
      ? null
      : {
          symbol,
          interval,
          origin,
          at: picked === null ? null : barSeconds(picked),
          extended: extendedHoursOn(extendedSetting, interval, info?.hasExtendedHours === true),
        },
  );
  // The study is on daily bars: at an intraday cursor its day has not closed yet.
  const day =
    origin !== null && typeof cursor === 'number' ? origin - (origin % DAY_S) - 1 : origin;
  const study = useNewsStudy({ symbol, origin: day });
  const verdict = study.data === undefined ? null : newsVerdict(study.data);
  const data = news.data;
  const knobs = useSettingsStore((s) => s.news);
  const nowS = useNow(null).getTime() / 1000;
  // New since you looked: the time seen before is read once as the tab opens on the symbol (not
  // in a replay, nor on a picked bar; from fresh data, not the invalidated cache of the last
  // look), then the newest headline shown is stored as seen.
  const [look, setLook] = useState<Look | null>(null);
  if (
    origin === null &&
    picked === null &&
    !news.isStale &&
    data?.symbol === symbol &&
    look?.symbol !== symbol
  ) {
    setLook({ symbol, seen: data.seen, newest: newestOf(data.bars) });
  }
  const { mutate: markSeen } = useMarkSeen();
  useEffect(() => {
    if (look !== null && look.newest > (look.seen ?? 0)) {
      markSeen({ symbol: look.symbol, time: look.newest });
    }
  }, [look, markSeen]);
  const seen = origin === null && look?.symbol === symbol ? look : null;
  const fresh = (time: number) => seen !== null && isNew(time, seen.seen, nowS, knobs.days_back);
  const newCount =
    data?.bars.reduce((n, b) => n + b.headlines.filter((h) => fresh(h.time)).length, 0) ?? 0;
  const earnings =
    info?.type === 'stock' && data !== undefined && picked === null
      ? data.bars
          .flatMap((b) => b.headlines)
          .filter((h) => h.tags.includes('earnings') && h.time > nowS - knobs.days_back * DAY_S)
          .slice(0, 3)
      : [];
  const label = (bar: NewsBar) =>
    bar.time === null ? 'After the last close' : formatBarTime(bar.time, zone);

  return (
    <div className={panel.panel}>
      {study.isError ? (
        <p className={panel.empty} role="alert">
          No event study: {study.error.message}
        </p>
      ) : study.data === undefined ? (
        <Skeleton label="Studying the news days…" />
      ) : verdict === null ? (
        <p className={panel.empty}>No unusual news day with ten days after it yet.</p>
      ) : (
        <>
          <VerdictCard title={`${study.data.symbol} after unusual news`} verdict={verdict} />
          <Fold id="news">
            <NewsStudyTable study={study.data} />
          </Fold>
        </>
      )}
      {info?.type === 'stock' && (
        <section className={panel.section} aria-label="Earnings date">
          <h3 className={panel.heading}>Next earnings</h3>
          <EarningsDateForm symbol={symbol} />
          {earnings.length > 0 && (
            <ul className={styles.list}>
              {earnings.map((h) => (
                <li key={h.id} className={styles.meta}>
                  {h.headline} · <EventTime time={h.time} />
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      <section className={panel.section} aria-label="Headlines by bar">
        <div className={styles.head}>
          <h3 className={panel.heading}>
            {picked === null ? 'Latest headlines' : `Headlines of ${formatBarTime(picked, zone)}`}
          </h3>
          {newCount > 0 && seen !== null && data !== undefined && (
            <button
              type="button"
              className={styles.back}
              onClick={() => {
                const newest = newestOf(data.bars);
                setLook({ symbol, seen: newest, newest });
                markSeen({ symbol, time: newest });
              }}
            >
              Mark all seen ({format(newCount, 'count')} new)
            </button>
          )}
          {picked !== null && (
            <button
              type="button"
              className={styles.back}
              onClick={() => {
                setPick(null);
              }}
            >
              Show the latest
            </button>
          )}
        </div>
        {seconds ? (
          <p className={panel.empty}>Headlines are counted on bars of 1m or longer.</p>
        ) : news.isError ? (
          <p className={panel.empty} role="alert">
            No headlines: {news.error.message}
          </p>
        ) : data === undefined ? (
          <Skeleton label="Reading the headlines…" />
        ) : data.bars.length === 0 ? (
          <p className={panel.empty}>
            {data.since === null && !data.offered
              ? `No news for ${data.symbol}: headlines come from Alpaca, for US stocks and ETFs.`
              : picked === null
                ? 'No headlines downloaded yet: the backfill brings them back to 2015.'
                : 'No headline on this bar.'}
          </p>
        ) : (
          data.bars.map((bar) => (
            <section key={String(bar.time)} className={styles.bar} aria-label={label(bar)}>
              <h4 className={styles.when}>
                <span>{label(bar)}</span>
                <span className={styles.count}>
                  {bar.count ?? `${String(bar.headlines.length)}+`}
                  {bar.ratio !== null && ` · ×${f2(bar.ratio)} usual`}
                </span>
                {bar.unusual && <span className={styles.unusual}>Unusual</span>}
              </h4>
              <ul className={styles.list}>
                {bar.headlines.map((h) => (
                  <li key={h.id}>
                    {fresh(h.time) && <Badge>New</Badge>}{' '}
                    {h.url === '' ? (
                      h.headline
                    ) : (
                      <a href={h.url} target="_blank" rel="noopener noreferrer">
                        {h.headline}
                      </a>
                    )}
                    <span className={styles.meta}>
                      {h.source} · <EventTime time={h.time} />
                      {h.day !== null && moveText(data.moves[h.day]) !== null && (
                        <> · {moveText(data.moves[h.day])}</>
                      )}
                    </span>
                    <span className={styles.tags}>
                      {h.day !== null && isMoving(data.moves[h.day], knobs.moving_pct) && (
                        <Badge tone="warning">MOVING</Badge>
                      )}
                      {h.tags
                        .filter((t) => knobs.tags?.includes(t) ?? true)
                        .map((t) => (
                          <Badge key={t}>{t}</Badge>
                        ))}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ))
        )}
      </section>
      <p className={`${panel.note} ${panel.section}`}>
        {data !== undefined && data.since !== null && `Headlines since ${formatDay(data.since)}. `}
        Counted per bar from past bars only (
        <LearnLink target="news">how they are counted</LearnLink>), with no sentiment; tags are
        keyword rules (<LearnLink target="news-before-the-trade">the rules</LearnLink>). A headline
        is information, not a recommendation; a research tool, not investment advice.
      </p>
    </div>
  );
}
