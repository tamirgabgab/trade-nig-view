import { useState } from 'react';

import { useSymbols } from '../api/market.ts';
import { marketDay, valueOf, type MarketGroup, type StockRow } from '../api/markets.ts';
import { formatDay } from '../components/calendar.ts';
import { direction, format, inColor } from '../components/formatNumber.ts';
import { isMarketOpen } from '../components/marketHours.ts';
import { PickBar } from '../components/PickBar.tsx';
import { PickBox } from '../components/PickBox.tsx';
import rowPicks from '../components/Picks.module.css';
import { Sparkline } from '../components/Sparkline.tsx';
import { useNow } from '../components/useNow.ts';
import { useRowPicks } from '../components/useRowPicks.ts';
import { signedPercent } from '../research/format.ts';
import styles from './Markets.module.css';
import { SegmentedControl } from '../components/SegmentedControl.tsx';

/** Each list's length (G5-7). */
const SHOWN = 5;
const LISTS = [
  ['up', 'Up'],
  ['down', 'Down'],
  ['volume', 'Volume'],
] as const;
type List = (typeof LISTS)[number][0];

/** `now`'s date ('YYYY-MM-DD') where the market is. */
const localDate = (now: Date, timeZone: string) =>
  new Intl.DateTimeFormat('en-CA', { timeZone }).format(now);

/**
 * The movers (G5-7, G5-9): one market at a time, the US first, so a part day is never set against
 * a full one. Up and Down follow the period (the day's change, live where streamed; else the
 * period's return); Volume ranks the last bar's volume against the 20 sessions before it. Only the
 * stocks of the market's newest session count (`marketDay`). A symbol charts it; several rows
 * are picked for one action on them (WV3).
 */
export function Movers({
  groups,
  period,
  onChart,
}: {
  groups: readonly MarketGroup[];
  period: string;
  onChart: (symbol: string) => void;
}) {
  const markets = [...new Set(groups.map((g) => g.market))];
  const [picked, setPicked] = useState('US');
  const [list, setList] = useState<List>('up');
  const market = markets.includes(picked) ? picked : (markets[0] ?? '');
  const { held, session, today, barDay, current } = marketDay(groups, market);
  const day = period === '1D';
  const counted = day ? today : current;
  const on = day ? session : barDay;
  // The bars are of today where the market is, and it is open: their volume is the day's so far.
  const info = useSymbols().data?.find((s) => s.symbol === current[0]?.symbol);
  const now = useNow(60_000);
  const running =
    info !== undefined && barDay === localDate(now, info.timezone) && isMarketOpen(info, now);

  let rows: [StockRow, number][];
  if (list === 'volume') {
    rows = current
      .flatMap((r): [StockRow, number][] => (r.volumeRatio === null ? [] : [[r, r.volumeRatio]]))
      .sort((a, b) => b[1] - a[1]);
  } else {
    const sign = list === 'up' ? 1 : -1;
    rows = counted
      .flatMap((r): [StockRow, number][] => {
        const v = valueOf(r, period);
        return v === null || v * sign <= 0 ? [] : [[r, v]];
      })
      .sort((a, b) => (b[1] - a[1]) * sign);
  }
  rows = rows.slice(0, SHOWN);
  const picks = useRowPicks(
    rows.map(([r]) => ({ id: r.symbol, symbol: r.symbol })),
    `${market} ${list} ${period}`,
  );
  const when = on === null ? '' : formatDay(on);
  const choose = <T extends string>(
    label: string,
    options: readonly (readonly [T, string])[],
    value: T,
    set: (v: T) => void,
  ) => (
    <SegmentedControl
      label={label}
      options={options.map(([id, name]) => ({ value: id, label: name }))}
      value={value}
      onChange={set}
    />
  );

  return (
    <section className={styles.card} aria-labelledby="markets-movers">
      <div className={styles.cardHead}>
        <h2 id="markets-movers" className={styles.title}>
          Movers
        </h2>
        {choose(
          'Market',
          markets.map((m) => [m, m] as const),
          market,
          setPicked,
        )}
      </div>
      {choose('List', LISTS, list, setList)}
      {held === 0 ? (
        <p className={styles.meta}>
          No {market} stock has its daily bars yet: they are downloading.
        </p>
      ) : (
        <>
          <table
            className={`${styles.list} ${rowPicks.list}`}
            data-picking={picks.symbols.length > 0 ? '' : undefined}
            aria-label={`${market}: ${list === 'volume' ? 'volume against its average' : `${list} ${day ? 'on the day' : `over ${period}`}`}`}
          >
            <colgroup>
              <col style={{ width: '25%' }} />
              <col style={{ width: 44 }} />
              <col />
              <col style={{ width: '25%' }} />
            </colgroup>
            <thead>
              <tr>
                <th scope="col">Symbol</th>
                <th scope="col">
                  <span className="visually-hidden">Last 20 days</span>
                </th>
                <th scope="col" className={styles.name}>
                  Name
                </th>
                <th scope="col">{list === 'volume' ? 'Volume' : day ? 'Day' : period}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(([row, value]) => (
                <tr key={row.symbol} {...picks.row(row.symbol)}>
                  <th scope="row">
                    <button
                      type="button"
                      className={styles.symbol}
                      data-symbol-menu={row.symbol}
                      title={`Chart ${row.display}`}
                      onClick={() => {
                        onChart(row.symbol);
                      }}
                    >
                      {row.display}
                    </button>
                    <PickBox picks={picks} id={row.symbol} name={row.display} />
                  </th>
                  <td>
                    <Sparkline values={row.spark} />
                  </td>
                  <td className={styles.name} title={`${row.name} (${row.sector})`}>
                    {row.name}
                  </td>
                  {list === 'volume' ? (
                    <td>{format(value, 'ratio')}×</td>
                  ) : (
                    <td className={styles[direction(value)]}>{inColor(signedPercent(value))}</td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          <PickBar picks={picks} />
          {rows.length === 0 && (
            <p className={styles.meta}>
              {list === 'volume'
                ? 'No stock has 20 sessions of volume before its last.'
                : `No stock ${list === 'up' ? 'rose' : 'fell'} ${day ? `on ${when}` : `over ${period}`}.`}
            </p>
          )}
          <p className={styles.meta}>
            {list === 'volume'
              ? `The volume of ${barDay === null ? '' : formatDay(barDay)}${running ? ' so far' : ''} over the mean of the 20 sessions before it, of ${String(current.length)} of ${String(held)} stocks.`
              : `${day ? `The change on ${when}` : `The ${period} total return to ${when}`}, of the ${String(counted.length)} of ${String(held)} stocks priced on that day.`}
          </p>
        </>
      )}
    </section>
  );
}
