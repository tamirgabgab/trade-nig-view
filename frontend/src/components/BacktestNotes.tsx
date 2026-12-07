import type { BacktestQuery, BacktestResult } from '../api/backtest.ts';
import { isIntraday, type Interval } from '../api/bars.ts';
import { CalcNote } from './CalcNote.tsx';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';
import { barsText, costsText, sizingText, spreadText } from './strategyText.ts';

const pct = formatFraction;
const n = (count: number) => format(count, 'count');

/**
 * What a backtest's numbers rest on (B1 to E8): the hindsight ceiling, the opposite entries and
 * conflicts, the bars, costs and sizing, and the notes on auctions, halts and the volatility
 * forecast. In the results panel's Performance tab, beside the numbers (UX8: shown once).
 */
export function BacktestNotes({
  data,
  query,
  capPeriod,
  crypto,
}: {
  data: BacktestResult;
  query: BacktestQuery;
  capPeriod: string | undefined;
  crypto: boolean;
}) {
  const d = data.decisions;
  return (
    <div className={f.section}>
      <CalcNote calc={data.calc} />
      <p className={f.note}>
        Hindsight ceiling (reversals and conflicts decided with the future: not achievable): net
        annual return {pct(data.hindsight.cagr)}, net profit{' '}
        {format(data.hindsight.netProfit, 'money', { signed: true })}.
      </p>
      <p className={f.note}>
        {n(d.opposite)} opposite entries in a position (reversed {n(d.reversed)}, closed{' '}
        {n(d.closed)}, held {n(d.held)}); {n(d.conflicts)} bars with both entries (long{' '}
        {n(d.conflict_long)}, short {n(d.conflict_short)}, neither {n(d.conflict_none)});{' '}
        {n(d.skipped_by_cap)} entries over the cap of {n(data.maxTrades)} a {capPeriod ?? 'period'}.
      </p>
      {Object.keys(d.scores).length > 0 && (
        <p className={f.note}>
          After an opposite entry, over {n(data.reversalWindow)} bars, a year: reverse{' '}
          {pct(d.scores['reverse'] ?? null)}, close {pct(d.scores['close'] ?? null)}, hold{' '}
          {pct(d.scores['hold'] ?? null)}.
        </p>
      )}
      <p className={f.note}>
        Over {n(data.bars)} {data.interval} bars
        {barsText(data.time, data.source, crypto ? 'crypto' : undefined)},{' '}
        {costsText(query.settings)}, each trade with {sizingText(query.strategy.sizing)}
        {data.openAtEnd ? '; the open trade closed at the last close' : ''}
        {d.unsized > 0
          ? `; ${n(d.unsized)} entries unsized (no stop level, forecast or VaR history yet, or under one share)`
          : ''}
        {d.expired + d.cancelled > 0
          ? `; ${n(d.expired)} entry orders expired unfilled, ${n(d.cancelled)} cancelled`
          : ''}
        .{' '}
        {spreadText(
          query.settings.spread,
          data.spread,
          data.symbol,
          isIntraday(data.interval as Interval),
        )}
      </p>
      {data.auctionNote !== null && (
        <p className={f.note} role="status">
          Auction fills: {data.auctionNote}.
        </p>
      )}
      {data.haltNote !== null && (
        <p className={f.note} role="status">
          Trading halts: {data.haltNote}.
        </p>
      )}
      {data.volatilityNote !== null && (
        <p className={f.note} role="status">
          No HAR-RV forecast to size by: {data.volatilityNote}. No entry opened; no other forecast
          was used in its place.
        </p>
      )}
    </div>
  );
}
