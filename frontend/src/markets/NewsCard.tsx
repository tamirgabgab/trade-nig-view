import type { NewsSummary } from '../api/markets.ts';
import { formatDay } from '../components/calendar.ts';
import { plural } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import styles from './Markets.module.css';

/**
 * The headlines of the US stocks' last session (G5-1): how many there were, and the stocks with
 * the most against their usual, by the News indicator's rule (E9). A stock opens its chart with
 * its News tab. A stock whose headlines of that day are not downloaded is left out, never counted
 * as none.
 */
export function NewsCard({
  news,
  onNews,
}: {
  news: NewsSummary;
  onNews: (symbol: string) => void;
}) {
  const day = news.day === null ? '—' : formatDay(news.day);
  return (
    <section className={styles.card} aria-labelledby="markets-news">
      <div className={styles.cardHead}>
        <h2 id="markets-news" className={styles.title}>
          News
        </h2>
        <span className={styles.meta}>{day}</span>
      </div>
      {news.top.length > 0 && (
        <table
          className={styles.list}
          aria-label={`The most headlines against their usual, ${day}`}
        >
          <thead>
            <tr>
              <th scope="col">Symbol</th>
              <th scope="col">Headlines</th>
              <th scope="col">Against usual</th>
            </tr>
          </thead>
          <tbody>
            {news.top.map((row) => (
              <tr key={row.symbol}>
                <th scope="row">
                  <button
                    type="button"
                    className={styles.symbol}
                    title={`Chart ${row.display} with its news`}
                    onClick={() => {
                      onNews(row.symbol);
                    }}
                  >
                    {row.display}
                  </button>
                </th>
                <td>{row.count}</td>
                <td className={row.unusual ? styles.unusual : undefined}>
                  {row.ratio === null ? '—' : `${row.ratio.toFixed(1)}×`}
                  {row.unusual && ' unusual'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className={styles.meta}>
        {news.covered === 0
          ? news.offered
            ? `The headlines of ${day} are still downloading.`
            : "No headlines are downloaded: they come from Alpaca's news, with its keys set."
          : `${plural(news.headlines, 'headline')} of the ${plural(news.covered, 'US stock')} with that day downloaded${news.top.length === 0 ? ': none of them had one.' : '.'} Against usual: the count over the median of the 60 sessions before (at least 1); unusual at three times that and three headlines or more, as the `}
        {news.covered > 0 && (
          <>
            <LearnLink target="news">News</LearnLink> indicator has it.
          </>
        )}
      </p>
    </section>
  );
}
