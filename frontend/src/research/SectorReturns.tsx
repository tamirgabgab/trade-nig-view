import { Fragment, useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  TREND_WINDOW,
  useSectorReturns,
  type Basis,
  type ReturnRow,
  type SectorGroup,
} from '../api/sectors.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { points, signedPercent, trendText } from './format.ts';
import { SectorDot } from './SectorDot.tsx';
import styles from './Research.module.css';
import { datesIn } from '../components/calendar.ts';

/** The return that takes a period's strongest colour: a week moves less than three years. */
const FULL: Record<string, number> = {
  '1W': 0.05,
  '1M': 0.1,
  '3M': 0.15,
  YTD: 0.25,
  '1Y': 0.3,
  '3Y': 0.6,
};

/** A cell's colour: the up or down colour mixed into the background by the size of the return
 *  (a diverging scale around a neutral zero); the text keeps the text colour. */
function heat(value: number | null, period: string): string | undefined {
  if (value === null || value === 0) return undefined;
  const share = Math.round(8 + 37 * Math.min(Math.abs(value) / (FULL[period] ?? 0.3), 1));
  const hue = value > 0 ? 'var(--color-up)' : 'var(--color-down)';
  return `color-mix(in srgb, ${hue} ${String(share)}%, var(--color-bg))`;
}

const BASIS_WORD: Record<Basis, string> = { total: 'total return', price: 'price return' };

interface RowProps {
  row: ReturnRow;
  periods: readonly string[];
  basis: Basis;
  /** What the row is set against (its sector's ETF, the market); null: nothing. */
  against: string | null;
  /** The reference has bars (a row without bars says so itself). */
  referenceReady: boolean;
  /** The basis of the comparison: price against an index, whatever the page shows. */
  relativeBasis: Basis;
  window: number;
  onChart: (symbol: string) => void;
  onStrength: (symbol: string) => void;
}

/** The cells of one symbol (a plain function: the file's one component is the table). */
function cells({ row, periods, basis, against, relativeBasis, window, ...on }: RowProps) {
  // Why a cell or a trend is empty: no bars yet is not a short history.
  const waiting =
    row.last === null
      ? `${row.display}: its daily bars are not here yet`
      : !on.referenceReady && against !== null
        ? `${against}: its daily bars are not here yet`
        : null;
  return (
    <>
      {periods.map((period) => {
        const value = row.returns[period] ?? null;
        const relative = row.relative?.[period] ?? null;
        const versus =
          against === null || relative === null
            ? ''
            : `; ${points(relative)} points against ${against}` +
              (relativeBasis === basis ? '' : ` (${BASIS_WORD[relativeBasis]} on both sides)`);
        return (
          <td
            key={period}
            className={styles.cell}
            style={{ background: heat(value, period) }}
            title={
              value === null
                ? row.last === null
                  ? `${row.display}: its daily bars are not here yet`
                  : `${row.display} ${period}: its history does not reach back that far`
                : `${row.display} ${period}: ${signedPercent(value, 2)} (${BASIS_WORD[basis]})${versus}`
            }
          >
            {signedPercent(value)}
            {against !== null && <span className={styles.relative}>{points(relative)}</span>}
          </td>
        );
      })}
      <td>
        {against === null ? (
          ''
        ) : (
          <button
            type="button"
            className={styles.link}
            aria-label={`Relative strength of ${row.display} against ${against}: ${trendText(row.trend, row.direction)}`}
            title={
              row.direction === null
                ? (waiting ?? `Fewer than ${String(window)} sessions shared with ${against}`)
                : `Against ${against}, the fitted line of its relative strength changed ${signedPercent(row.trend, 2)} over ${String(window)} sessions: open the chart`
            }
            onClick={() => {
              on.onStrength(row.symbol);
            }}
          >
            {trendText(row.trend, row.direction)}
          </button>
        )}
      </td>
    </>
  );
}

/**
 * Returns by sector and period (E2, ADR 0067): each sector's ETF against the market, and, opened,
 * its members against the ETF. A cell's second line is the difference from the reference in
 * percentage points; the last column is the trend of the relative strength against it.
 */
export function SectorReturns({
  basis,
  onChart,
  onStrength,
}: {
  basis: Basis;
  onChart: (symbol: string) => void;
  onStrength: (symbol: string) => void;
}) {
  const query = useSectorReturns(basis, TREND_WINDOW);
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const data = query.data;
  if (query.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(query.error)}
      </p>
    );
  }
  if (data === undefined) {
    return (
      <p className={styles.note} role="status">
        Loading the sectors…
      </p>
    );
  }
  if (data.groups.length === 0) {
    return <p className={styles.note}>No symbol of the universe has a sector.</p>;
  }
  const market = data.market;
  const shared = { periods: data.periods, basis, window: data.window, onChart, onStrength };
  const symbol = (row: ReturnRow) => (
    <button
      type="button"
      className={styles.link}
      title={`Chart ${row.display}${row.last === null ? '' : ` (returns as of ${datesIn(row.last)})`}`}
      onClick={() => {
        onChart(row.symbol);
      }}
    >
      {row.display}
    </button>
  );
  const toggle = (group: SectorGroup) => {
    setOpen((was) => {
      const next = new Set(was);
      if (!next.delete(group.name)) next.add(group.name);
      return next;
    });
  };

  return (
    <>
      {data.missing.length > 0 && (
        <p className={styles.note} role="status">
          Still downloading: {data.missing.join(', ')}. Their rows fill in by themselves.
        </p>
      )}
      {data.failed.length > 0 && (
        <p className={styles.error} role="alert">
          No daily bars could be loaded for {data.failed.join(', ')}: see Backfill in the Data
          quality tab.
        </p>
      )}
      <table className={styles.table} aria-label="Returns by sector">
        <thead>
          <tr>
            <th scope="col">Sector</th>
            {data.periods.map((p) => (
              <th key={p} scope="col">
                {p}
              </th>
            ))}
            <th
              scope="col"
              title="The fitted change of the relative strength against its reference"
            >
              RS trend ({data.window})
            </th>
          </tr>
        </thead>
        <tbody>
          {market !== null && (
            <tr className={styles.sector}>
              <th scope="row">
                {symbol(market)}
                <span className={styles.name}>the market</span>
              </th>
              {cells({
                row: market,
                against: null,
                referenceReady: false,
                relativeBasis: basis,
                ...shared,
              })}
            </tr>
          )}
          {data.groups.map((group) => {
            const bench = group.benchmark;
            const shown = open.has(group.name);
            const relativeBasis: Basis = group.priceOnly ? 'price' : basis;
            return (
              <Fragment key={group.name}>
                <tr className={styles.sector}>
                  <th scope="row">
                    <button
                      type="button"
                      className={styles.link}
                      aria-expanded={shown}
                      onClick={() => {
                        toggle(group);
                      }}
                    >
                      {shown ? '▾' : '▸'} <SectorDot sector={group.name} />
                      {group.name}
                    </button>
                    {bench !== null && <span className={styles.name}>{symbol(bench)}</span>}
                  </th>
                  {bench !== null &&
                    cells({
                      row: bench,
                      against: bench.relative === null ? null : (market?.display ?? null),
                      referenceReady: market?.last != null,
                      relativeBasis: basis,
                      ...shared,
                    })}
                </tr>
                {shown &&
                  group.members.map((row) => (
                    <tr key={row.symbol} className={styles.member}>
                      <th scope="row">
                        {symbol(row)}
                        <span className={styles.name}>{row.name}</span>
                      </th>
                      {cells({
                        row,
                        against: bench?.display ?? null,
                        referenceReady: bench?.last != null,
                        relativeBasis,
                        ...shared,
                      })}
                    </tr>
                  ))}
                {shown && group.priceOnly && bench !== null && (
                  <tr>
                    <td colSpan={data.periods.length + 2} className={styles.note}>
                      Against {bench.display} both sides are price returns: an index pays no
                      dividends.
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
      <p className={styles.note}>
        {basis === 'total' ? 'Total returns (dividends reinvested)' : 'Price returns'} by calendar
        date from each symbol&apos;s last bar: 1W is seven days back, 1M to 3Y the same day of the
        month, YTD from the last close of the year before. A cell&apos;s second line is the
        difference from its reference in percentage points: a sector&apos;s ETF against{' '}
        {market?.display ?? 'the market'}, a member against its ETF. Open a sector for its members.
        Explained, with the formulas, in{' '}
        <LearnLink target="sector-returns">Sector returns</LearnLink>.
      </p>
    </>
  );
}
