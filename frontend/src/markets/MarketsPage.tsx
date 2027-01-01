import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useMarketsOverview } from '../api/markets.ts';
import { PageBackdrop } from '../components/PageBackdrop.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { symbolName } from '../components/symbolName.ts';
import planner from '../planner/Planner.module.css';
import research from '../research/Research.module.css';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { BreadthCard } from './BreadthCard.tsx';
import { IndexTiles } from './IndexTiles.tsx';
import { MacroCard } from './MacroCard.tsx';
import { MacroHistoryCard } from './MacroHistoryCard.tsx';
import { MarketMap } from './MarketMap.tsx';
import styles from './Markets.module.css';
import { Movers } from './Movers.tsx';
import { NewsCard } from './NewsCard.tsx';
import { SectorList } from './SectorList.tsx';
import { showOnChart } from '../components/showOnChart.ts';

/** The day first, then `/sectors/returns`' periods (G5-6). */
const DAY = '1D';

/**
 * The market overview (G5, ADR 0084): the index tiles on top; the sector map on the left, the
 * movers, breadth, news and Israel's macro values beside it (under it below 1100 px), and Israel's
 * rates and inflation over time across the bottom (M2). Read from
 * the cache every minute, the US stocks and ETFs priced live in market hours. The chart stays
 * mounted under the page; a symbol charts it.
 */
export function MarketsPage({ className }: { className: string | undefined }) {
  const query = useMarketsOverview();
  const [period, setPeriod] = useState(DAY);
  const data = query.data;
  const phone = onPhone(); // a list of the sectors in place of the map, and the order read there (PH3)
  const periods = [DAY, ...(data?.periods ?? [])];
  const news = data && (
    <NewsCard
      news={data.news}
      onNews={(symbol) => {
        showOnChart(symbol, { tab: 'news' });
      }}
    />
  );
  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Markets">
      <PageHeader title="Markets" guide="guide-markets#opening-markets" />
      <PageBackdrop>
        <div className={styles.page}>
          {query.isError && (
            <p className={research.error} role="alert">
              {errorText(query.error)}
            </p>
          )}
          {data === undefined && !query.isError && (
            <p className={research.note} role="status">
              Loading the markets…
            </p>
          )}
          {data !== undefined && (
            <>
              {data.missing.length > 0 && (
                <p className={research.note} role="status">
                  Still downloading: {data.missing.map(symbolName).join(', ')}. They fill in by
                  themselves.
                </p>
              )}
              {data.failed.length > 0 && (
                <p className={research.error} role="alert">
                  No daily bars could be loaded for {data.failed.map(symbolName).join(', ')}.
                </p>
              )}
              <IndexTiles tiles={data.indexes} onChart={showOnChart} />
              <div className={styles.layout}>
                {!phone && (
                  <MarketMap
                    groups={data.groups}
                    periods={periods}
                    period={period}
                    onPeriod={setPeriod}
                    onChart={showOnChart}
                    onResearch={(sector) => {
                      useUiStore.getState().openSector(sector);
                    }}
                  />
                )}
                <div className={styles.column}>
                  <Movers groups={data.groups} period={period} onChart={showOnChart} />
                  {phone && (
                    <SectorList
                      groups={data.groups}
                      periods={periods}
                      period={period}
                      onPeriod={setPeriod}
                      onChart={showOnChart}
                    />
                  )}
                  {phone && news}
                  <BreadthCard markets={data.markets} groups={data.groups} />
                  {!phone && news}
                  <MacroCard />
                </div>
              </div>
              <MacroHistoryCard />
            </>
          )}
        </div>
      </PageBackdrop>
    </section>
  );
}
