import { useMemo, useState } from 'react';

import { useAlertActions } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useOrbScan, type ScanRow } from '../api/scan.ts';
import { activeWatchlist, useWatchlists } from '../api/watchlists.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import styles from './AlertsPanel.module.css';
import { Button } from './Button.tsx';
import { EventTime } from './EventTime.tsx';
import panel from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { Skeleton } from './Skeleton.tsx';
import { ageText } from './sizingView.ts';

type Side = 'long' | 'short' | 'both';

const STATES: Record<ScanRow['state'], string> = {
  not_open: 'Not open yet',
  forming: 'Range forming',
  waiting: 'Waiting',
  triggered: 'Matched the rule',
  expired: 'Expired',
  no_data: 'No data',
};

/**
 * The Scan tab (DT6, ADR 0127): the ORB scan of the open watchlist (or the universe), each row's
 * state today, most traded first, refreshed at each 5m bar's close while the entry window is open.
 * A row matched a rule; it is not a buy. Alert me arms the row's ORB trigger as a dated alert.
 */
export function ScanPanel() {
  const knobs = useSettingsStore((s) => s.scan);
  const check = useSettingsStore((s) => s.check);
  const setSymbol = useChartStore((s) => s.setSymbol);
  const showToast = useUiStore((s) => s.showToast);
  const lists = useWatchlists().data;
  const activeName = useWatchlistStore((s) => s.active);
  const symbolList = useSymbols().data;
  const { create } = useAlertActions();
  // Settings' side and universe until changed here (a Settings change shows at once).
  const [sideHere, setSide] = useState<Side | null>(null);
  const [universeHere, setUniverse] = useState<boolean | null>(null);
  const side = sideHere ?? knobs.side;
  const universe = universeHere ?? knobs.universe;
  const symbols = useMemo(
    () =>
      lists === undefined
        ? []
        : [
            ...new Set(
              activeWatchlist(lists, activeName)?.sections.flatMap((s) => s.symbols) ?? [],
            ),
          ].slice(0, 200),
    [lists, activeName],
  );
  const scan = useOrbScan(
    { symbols, scan: { ...knobs, side, universe }, check },
    universe || symbols.length > 0,
  );
  const data = scan.data;
  const tick = (s: string) => symbolList?.find((x) => x.symbol === s)?.decimals ?? 2;

  const alertMe = (r: ScanRow) => {
    create({
      symbol: r.symbol,
      title: `${r.display} ORB ${r.side} trigger (${format(knobs.minutes, 'count')} min)`,
      trigger: 'once',
      active: true,
      rule: {
        kind: 'orb',
        side: r.side,
        minutes: knobs.minutes,
        volume_x: knobs.volume_x ?? null,
        window_end: check.window_end,
      },
    })
      .then((made) => {
        showToast(`Alert set: ${made.title}${made.note === null ? '' : `. ${made.note}`}`);
      })
      .catch((e: unknown) => {
        showToast(`The alert could not be set: ${errorText(e)}`);
      });
  };

  return (
    <div className={panel.panel}>
      <div className={styles.head}>
        <label>
          Side{' '}
          <select
            aria-label="Side"
            value={side}
            onChange={(event) => {
              const v = event.target.value;
              setSide(v === 'short' || v === 'both' ? v : 'long');
            }}
          >
            <option value="long">Long</option>
            <option value="short">Short</option>
            <option value="both">Both</option>
          </select>
        </label>
        <label>
          <input
            type="checkbox"
            checked={universe}
            onChange={(event) => {
              setUniverse(event.target.checked);
            }}
          />{' '}
          Universe
        </label>
        <Button
          onClick={() => {
            void scan.refetch();
          }}
          disabled={scan.isFetching}
        >
          Scan now
        </Button>
      </div>
      {!universe && symbols.length === 0 ? (
        <p className={panel.empty}>
          The open watchlist is empty: add symbols, or scan the universe.
        </p>
      ) : scan.isError ? (
        <p className={panel.empty} role="alert">
          The scan failed: {errorText(scan.error)}
        </p>
      ) : data === undefined ? (
        <Skeleton label="Scanning…" />
      ) : (
        <section className={panel.section} aria-label="Scan results">
          <p className={panel.summary}>
            {format(knobs.minutes, 'count')}-minute range on 5m bars, as of{' '}
            <EventTime time={Math.round(data.as_of)} />; the entry window ends{' '}
            <EventTime time={data.window_end} />. {format(data.candidates, 'count')} past the
            closes’ check.
            {data.no_data > 0 &&
              ` Partial: ${format(data.no_data, 'count')} rows without today’s bars.`}
          </p>
          {data.rows.length === 0 ? (
            <p className={panel.empty}>No symbol to scan.</p>
          ) : (
            <div className={panel.scroll}>
              <table className={panel.table}>
                <thead>
                  <tr>
                    <th scope="col">Symbol</th>
                    <th scope="col">State</th>
                    <th scope="col">Level</th>
                    <th scope="col">Last</th>
                    <th scope="col">Distance</th>
                    <th scope="col">Rel. volume</th>
                    <th scope="col">Alert</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rows.map((r) => (
                    <tr key={`${r.symbol}:${r.side}`}>
                      <th scope="row">
                        <button
                          type="button"
                          className={styles.link}
                          title={`Show ${r.symbol} on the chart`}
                          onClick={() => {
                            setSymbol(r.symbol);
                          }}
                        >
                          {r.display}
                        </button>{' '}
                        {r.side === 'long' ? '↑' : '↓'}
                      </th>
                      <td title={r.note ?? undefined}>
                        {STATES[r.state]}
                        {r.trigger_time !== null && r.trigger_price !== null && (
                          <>
                            {' '}
                            at {format(r.trigger_price, 'price', { decimals: tick(r.symbol) })} (
                            <EventTime time={r.trigger_time} />)
                          </>
                        )}
                        {r.volume_low &&
                          r.state !== 'triggered' &&
                          ': closed beyond, volume too low'}
                      </td>
                      <td>{format(r.level, 'price', { decimals: tick(r.symbol) })}</td>
                      <td title={r.age_s === null ? undefined : ageText(r.age_s)}>
                        {format(r.last, 'price', { decimals: tick(r.symbol) })}
                        {r.age_s !== null && ` · ${ageText(r.age_s)}`}
                      </td>
                      <td>{format(r.distance_pct, 'percent')}</td>
                      <td>
                        {r.relative_volume === null
                          ? '—'
                          : `${format(r.relative_volume, 'ratio')}×`}
                      </td>
                      <td>
                        {(r.state === 'waiting' ||
                          r.state === 'forming' ||
                          r.state === 'not_open') && (
                          <button
                            type="button"
                            className={styles.link}
                            aria-label={`Alert me on ${r.display}'s ORB ${r.side} trigger`}
                            onClick={() => {
                              alertMe(r);
                            }}
                          >
                            Alert me
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {data.left_out.length > 0 && (
            <p className={panel.note}>
              Left out: {data.left_out.map((x) => `${x.symbol} (${x.reason})`).join(', ')}.
            </p>
          )}
        </section>
      )}
      <p className={`${panel.note} ${panel.section}`}>
        {data?.survivorship ??
          'Today’s listed symbols only: stocks delisted or bankrupt since are missing from the universe.'}{' '}
        A row matched a rule; it is not a buy and not advice. Paper only.
      </p>
    </div>
  );
}
