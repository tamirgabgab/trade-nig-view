import { isSecondInterval } from '../api/bars.ts';
import type { NewsBar } from '../api/news.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Badge } from './Badge.tsx';
import { EventTime } from './EventTime.tsx';
import { formatBarTime } from './formatClock.ts';
import panel from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { f2 } from './formatStats.ts';
import styles from './NewsPanel.module.css';
import { isMoving, moveText } from './newsView.ts';
import { Skeleton } from './Skeleton.tsx';
import { symbolName } from './symbolName.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import type { useSymbolNews } from './useSymbolNews.ts';

/** The chart's symbol's headlines by bar, the newest first, each with its source, time and tags: the
 *  News tab's list, and all of it on the phone (PH3). `picked`: one bar's; `fresh`: new since the last look. */
export function Headlines({
  news,
  picked,
  fresh,
}: {
  news: ReturnType<typeof useSymbolNews>['news'];
  picked: string | number | null;
  fresh: (time: number) => boolean;
}) {
  const zone = useDisplayTimeZone();
  const seconds = useChartStore((s) => isSecondInterval(s.interval));
  const knobs = useSettingsStore((s) => s.news);
  const data = news.data;
  const label = (bar: NewsBar) =>
    bar.time === null ? 'After the last close' : formatBarTime(bar.time, zone);
  return seconds ? (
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
        ? `No news for ${symbolName(data.symbol)}: headlines come from Alpaca, for US stocks and ETFs.`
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
            {bar.count === null
              ? `${format(bar.headlines.length, 'count')}+`
              : format(bar.count, 'count')}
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
                  .filter((t) => knobs.tags.includes(t))
                  .map((t) => (
                    <Badge key={t}>{t}</Badge>
                  ))}
              </span>
            </li>
          ))}
        </ul>
      </section>
    ))
  );
}
