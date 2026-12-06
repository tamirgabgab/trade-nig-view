import { extendedHoursOn, isSecondInterval } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { useNews, useNewsStudy, type NewsBar } from '../api/news.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useNewsStore } from '../store/newsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { formatDay } from './calendar.ts';
import { Fold } from './Fold.tsx';
import { EventTime } from './EventTime.tsx';
import { formatBarTime } from './formatClock.ts';
import panel from './ForecastPanel.module.css';
import { f2 } from './formatStats.ts';
import { LearnLink } from './LearnLink.tsx';
import styles from './NewsPanel.module.css';
import { NewsStudyTable } from './NewsStudyTable.tsx';
import { Skeleton } from './Skeleton.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { VerdictCard } from './VerdictCard.tsx';
import { newsVerdict } from './verdicts.ts';

const DAY_S = 86_400;

/**
 * The News tab (E9, ADR 0080): what the price did around the symbol's unusual news days (the event
 * study, on its verdict card), then its headlines by bar, newest first, or the bar a click on the
 * chart picked. In a replay only what came out by the cursor.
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
      <section className={panel.section} aria-label="Headlines by bar">
        <div className={styles.head}>
          <h3 className={panel.heading}>
            {picked === null ? 'Latest headlines' : `Headlines of ${formatBarTime(picked, zone)}`}
          </h3>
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
                    {h.url === '' ? (
                      h.headline
                    ) : (
                      <a href={h.url} target="_blank" rel="noopener noreferrer">
                        {h.headline}
                      </a>
                    )}
                    <span className={styles.meta}>
                      {h.source} · <EventTime time={h.time} />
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
        <LearnLink target="news">how they are counted</LearnLink>), with no sentiment. A research
        tool, not investment advice.
      </p>
    </div>
  );
}
