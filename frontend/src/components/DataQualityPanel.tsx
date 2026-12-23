import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  useDataQuality,
  useScoreboard,
  type ScoreboardInterval,
  type SeriesQuality,
} from '../api/quality.ts';
import { historyStart, sourceLabel } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { useChartStore } from '../store/chartStore.ts';
import { ActionsSummarySection } from './ActionsSummarySection.tsx';
import { BackfillSection } from './BackfillSection.tsx';
import { CorporateActionsSection } from './CorporateActionsSection.tsx';
import styles from './DataQualityPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { format } from './formatNumber.ts';
import { SpreadProfileSection } from './SpreadProfileSection.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';

const SERIES_LABEL: Record<string, string> = {
  '1D': 'Daily',
  '1h': '1 hour',
  '5m': '5 minutes',
  '1m': '1 minute',
  '1s': '1 second',
  '5m+ext': '5 minutes, extended hours',
  '1m+ext': '1 minute, extended hours',
};
const COMPARABLE: ScoreboardInterval[] = ['1m', '5m', '1h'];

function depth(s: SeriesQuality, from: string): string {
  if (s.moreOnScroll) return `older bars load as the chart scrolls back, to ${from}`;
  if (s.windowDays !== null) return `the provider keeps ~${String(s.windowDays)} days`;
  return 'all the history there is';
}

/** A bar's time as the chart shows it: a daily bar (UTC midnight) by its date, no clock time. */
const barTime = (s: SeriesQuality, t: number, zone: string) =>
  formatBarTime(s.series === '1D' ? new Date(t * 1000).toISOString().slice(0, 10) : t, zone);

/**
 * Data quality (ADR 0045): every cached series of the chart's symbol (where it came from, its
 * span, bars, freshness and depth), read from the cache only; on request an Alpaca series
 * against Yahoo's bars of the same days (the A1 scoreboard); the corporate actions against
 * Yahoo's; and the spread by time of day. Then, for every symbol (E1): the backfill queue's
 * table and the corporate-actions checks.
 */
export function DataQualityPanel() {
  const symbol = useChartStore((s) => s.symbol);
  const zone = useDisplayTimeZone();
  const quality = useDataQuality(symbol);
  const type = useSymbols().data?.find((x) => x.symbol === symbol)?.type;
  const from = historyStart(type);
  const series = quality.data ?? [];
  const alpaca = COMPARABLE.filter((i) =>
    series.some((s) => s.series === i && s.source === 'alpaca'),
  );
  const [picked, setPicked] = useState<ScoreboardInterval>('1m');
  const interval = alpaca.includes(picked) ? picked : (alpaca[0] ?? '1m');
  const [asked, setAsked] = useState<string | null>(null);
  const key = `${symbol}|${interval}`;
  const score = useScoreboard(symbol, interval, asked === key);

  return (
    <div className={styles.panel}>
      {quality.isError && <p className={styles.empty}>{errorText(quality.error)}</p>}
      {quality.data !== undefined && series.length === 0 && (
        <p className={styles.empty}>
          Nothing cached for {symbolName(symbol)} yet: open it on a chart first.
        </p>
      )}
      <ul className={styles.list} aria-label="Cached series">
        {series.map((s) => (
          <li key={s.series} className={styles.series}>
            <span className={styles.name}>{SERIES_LABEL[s.series] ?? s.series}</span>
            <span className={styles.source}>{sourceLabel(s.source, type)}</span>
            <span className={styles.detail}>
              {s.first === null || s.last === null
                ? 'no bars'
                : `${format(s.bars, 'count')} bars, ${barTime(s, s.first, zone)} to ${barTime(s, s.last, zone)}`}
            </span>
            <span className={styles.detail}>
              {depth(s, from)}; refreshed {formatBarTime(s.fetchedAt, zone)}
              {s.stale && <span className={styles.stale}> (stale)</span>}
            </span>
            {s.openDays !== null && s.unpricedDays !== null && (
              <span className={styles.detail}>
                {format(s.unpricedDays, 'count')} of {format(s.openDays, 'count')} open days have no
                bar (no price, none carried over)
              </span>
            )}
          </li>
        ))}
      </ul>
      {alpaca.length > 0 ? (
        <>
          <div className={styles.compare}>
            <select
              aria-label="Interval to compare"
              value={interval}
              onChange={(event) => {
                setPicked(event.target.value as ScoreboardInterval);
              }}
            >
              {alpaca.map((i) => (
                <option key={i} value={i}>
                  {SERIES_LABEL[i]}
                </option>
              ))}
            </select>
            <Button
              size="sm"
              onClick={() => {
                if (asked === key) void score.refetch();
                else setAsked(key);
              }}
            >
              Compare with Yahoo
            </Button>
          </div>
          {score.isFetching && <p className={styles.note}>Downloading Yahoo&apos;s bars…</p>}
          {score.isError && <p className={styles.note}>{errorText(score.error)}</p>}
          {score.data !== undefined && !score.isFetching && (
            <dl className={styles.score} aria-label="Alpaca against Yahoo">
              <dt>Bars in common</dt>
              <dd>{format(score.data.common, 'count')}</dd>
              <dt>Only in Alpaca / only in Yahoo</dt>
              <dd>
                {format(score.data.onlyAlpaca, 'count')} / {format(score.data.onlyYahoo, 'count')}
              </dd>
              <dt>Close difference, median (bp)</dt>
              <dd>{format(score.data.closeBpMedian, 'number')}</dd>
              <dt>Close difference, 99th percentile (bp)</dt>
              <dd>{format(score.data.closeBpP99, 'number')}</dd>
              <dt>Close difference, largest (bp)</dt>
              <dd>{format(score.data.closeBpMax, 'number')}</dd>
              <dt>Volume, Alpaca over Yahoo (median)</dt>
              <dd>{format(score.data.volumeRatioMedian, 'ratio')}</dd>
            </dl>
          )}
        </>
      ) : (
        series.length > 0 && (
          <p className={styles.note}>
            The comparison with Yahoo needs an Alpaca series (alpaca in DATA_PROVIDERS).
          </p>
        )
      )}
      <CorporateActionsSection symbol={symbol} />
      <SpreadProfileSection symbol={symbol} />
      <BackfillSection />
      <ActionsSummarySection />
    </div>
  );
}
