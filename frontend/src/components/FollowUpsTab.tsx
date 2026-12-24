import { useState } from 'react';

import { useFollowUps, type FollowUpRecord, type ShadowTrade } from '../api/followUps.ts';
import { useSymbols } from '../api/market.ts';
import { Button } from './Button.tsx';
import { CsvButton } from './CsvButton.tsx';
import { csvFileName } from './csv.ts';
import { followUpRecords, followUpTrades, zonesOf } from './csvTables.ts';
import { EventTime } from './EventTime.tsx';
import panel from './ForecastPanel.module.css';
import { format, plural } from './formatNumber.ts';
import { Gain } from './Gain.tsx';
import tree from './ObjectTree.module.css';
import { Skeleton } from './Skeleton.tsx';
import styles from './AlertsPanel.module.css';
import { symbolName } from './symbolName.ts';
import { TookItForm } from './TookItForm.tsx';

const EXITS: Record<NonNullable<ShadowTrade['code']>, string> = {
  target: 'at the target',
  stop: 'at the stop',
  neither: 'at the horizon',
  exit: 'on the exit condition',
  open: 'open',
};

const pct = (x: number | null | undefined) => format(x, 'fraction', { signed: true });
const r = (x: number | null | undefined) =>
  x == null ? '' : `, ${format(x, 'ratio', { signed: true })} R`;
const ci = (b: FollowUpRecord['mean_ci'], signed = true) =>
  b == null
    ? ''
    : ` (${format(b.low, 'fraction', { signed })} to ${format(b.high, 'fraction', { signed })})`;

/** A trade's line: its entry, where it is now (or how it ended), the benchmark and the range. */
function TradeLine({ t, decimals }: { t: ShadowTrade; decimals: number }) {
  const price = (x: number | null | undefined) =>
    x == null ? '—' : format(x * t.split, 'price', { decimals });
  const now = t.exit_price == null ? '—' : format(t.exit_price, 'price', { decimals });
  if (t.state === 'waiting')
    return (
      <span className={styles.meta}>
        Waiting for the next bar’s open{t.note ? `: ${t.note}` : ''}
      </span>
    );
  return (
    <>
      <span className={styles.meta}>
        Entry {price(t.entry)}
        {t.state === 'closed'
          ? ` · exit ${now} ${EXITS[t.code ?? 'open']}${t.both ? ' (its bar touched both)' : ''}`
          : ` · now ${now}`}{' '}
        · <Gain value={t.gross} text={pct(t.gross)} /> gross,{' '}
        <Gain value={t.net} text={pct(t.net)} /> net{r(t.r_net)}
      </span>
      <span className={styles.meta}>
        {t.bench_return != null && `${symbolName(t.benchmark)} ${pct(t.bench_return)} · `}
        best {pct(t.best)}, worst {pct(t.worst)}
        {t.stop_price != null && ` · stop ${price(t.stop_price)}`}
        {t.target_price != null && ` · target ${price(t.target_price)}`}
        {t.spread === 'assumed' && ` · spread assumed ${format(t.spread_pct, 'percent')} a side`}
        {t.fired_while_open > 0 && ` · ${plural(t.fired_while_open, 'firing')} while open`}
      </span>
      {t.note !== null && <span className={styles.meta}>{t.note}</span>}
    </>
  );
}

/** The record against the study its watcher came from (NT5's Watch this). */
function StudyLine({ study }: { study: NonNullable<FollowUpRecord['research']> }) {
  return (
    <>
      <span className={styles.meta}>
        Against its study “{study.study}”: {pct(study.mean_net)} net
        {ci({ low: study.low, high: study.high })} over {plural(study.n, 'occurrence')} at{' '}
        {plural(study.horizon, 'bar')}, {study.side}
      </span>
      {study.decayed && (
        <span className={styles.meta} role="status">
          The edge may have decayed: the record’s interval of the mean misses the study’s.
        </span>
      )}
    </>
  );
}

/** A record: its rates with their intervals, against buy-and-hold and the random bar. */
function RecordLine({ rec }: { rec: FollowUpRecord }) {
  return (
    <li className={`${tree.row} ${styles.row}`}>
      <span className={styles.text}>
        <span>{rec.title}</span>
        <span className={styles.meta}>
          {plural(rec.n, 'closed trade')}, {format(rec.live, 'count')} open
          {rec.fired_while_open > 0 && `, ${plural(rec.fired_while_open, 'firing')} while open`}
        </span>
        {rec.too_few ? (
          <span className={styles.meta}>
            Too few: {format(rec.n, 'count')} of the {format(rec.minimum, 'count')} closed trades a
            record needs (Settings › Notifications).
          </span>
        ) : (
          <>
            <span className={styles.meta}>
              Mean {pct(rec.mean_net)} net{ci(rec.mean_ci)} · won {format(rec.win_rate, 'fraction')}
              {ci(rec.win_ci, false)}
              {rec.mean_r != null &&
                ` · ${format(rec.mean_r, 'ratio', { signed: true })} R (${format(rec.r_ci?.low, 'ratio', { signed: true })} to ${format(rec.r_ci?.high, 'ratio', { signed: true })})`}
              {rec.hit_rate != null &&
                ` · target first ${format(rec.hit_rate, 'fraction')}${ci(rec.hit_ci, false)}`}
            </span>
            <span className={styles.meta}>
              Buy-and-hold over the same windows {pct(rec.hold)} · the random bar {pct(rec.random)}
              {rec.random_n > 0 && ` (${format(rec.random_n, 'count')} draws)`}
            </span>
          </>
        )}
        {rec.research != null && <StudyLine study={rec.research} />}
      </span>
    </li>
  );
}

/**
 * The Alerts panel's Follow-ups tab (NT4, ADR 0167): each firing's paper shadow trade, open
 * and closed, and each alert's record; CSV of both (LP10). "I took it" on an open trade records
 * a DT13 decision, prefilled from it. Paper only: no order is ever sent.
 */
export function FollowUpsTab() {
  const follow = useFollowUps();
  const symbols = useSymbols().data;
  const [taking, setTaking] = useState<string | null>(null);
  const decimals = (symbol: string) => symbols?.find((s) => s.symbol === symbol)?.decimals ?? 2;
  const data = follow.data;
  if (follow.isError)
    return (
      <p className={panel.empty} role="alert">
        No follow-ups: {follow.error.message}
      </p>
    );
  if (data === undefined) return <Skeleton label="Reading the follow-ups…" />;
  const open = data.trades.filter((t) => t.state !== 'closed');
  const closed = data.trades.filter((t) => t.state === 'closed');
  const zoneOf = zonesOf(symbols);

  const list = (trades: ShadowTrade[], empty: string) =>
    trades.length === 0 ? (
      <p className={tree.empty}>{empty}</p>
    ) : (
      <ul className={tree.list}>
        {trades.map((t) => (
          <li key={t.id} className={`${tree.row} ${styles.row} ${styles.stack}`}>
            <span className={styles.text}>
              <span>
                {symbolName(t.symbol)} · {t.title} · {t.side}
              </span>
              <span className={styles.meta}>
                Fired <EventTime time={Math.round(t.fired_at)} />
                {t.research && ' · research, nightly'}
                {t.decision_id !== null && ' · taken (in the journal)'}
              </span>
              <TradeLine t={t} decimals={decimals(t.symbol)} />
            </span>
            {t.state !== 'closed' && t.decision_id === null && taking !== t.id && (
              <Button
                size="sm"
                aria-label={`I took it: ${symbolName(t.symbol)} ${t.title}`}
                onClick={() => {
                  setTaking(t.id);
                }}
              >
                I took it
              </Button>
            )}
            {taking === t.id && (
              <TookItForm
                trade={t}
                decimals={decimals(t.symbol)}
                onDone={() => {
                  setTaking(null);
                }}
              />
            )}
          </li>
        ))}
      </ul>
    );

  return (
    <>
      <section className={tree.tree} aria-labelledby="follow-ups-open">
        <h3 id="follow-ups-open" className={tree.heading}>
          Open
        </h3>
        {list(open, 'No open follow-up: a watcher’s firing, or an alert’s with a plan, opens one.')}
      </section>
      <section className={tree.tree} aria-labelledby="follow-ups-closed">
        <div className={styles.logHead}>
          <h3 id="follow-ups-closed" className={tree.heading}>
            Closed
          </h3>
          {data.trades.length > 0 && (
            <CsvButton
              size="sm"
              name="follow-up trades"
              table={() => followUpTrades(data.trades, zoneOf)}
              file={() => csvFileName(['follow-ups', 'trades'])}
            />
          )}
        </div>
        {list(closed, 'No follow-up has closed yet.')}
      </section>
      <section className={tree.tree} aria-labelledby="follow-ups-records">
        <div className={styles.logHead}>
          <h3 id="follow-ups-records" className={tree.heading}>
            Records
          </h3>
          {data.records.length > 0 && (
            <CsvButton
              size="sm"
              name="follow-up records"
              table={() => followUpRecords(data.records)}
              file={() => csvFileName(['follow-ups', 'records'])}
            />
          )}
        </div>
        {data.records.length === 0 ? (
          <p className={tree.empty}>No record yet.</p>
        ) : (
          <ul className={tree.list}>
            {data.records.map((rec) => (
              <RecordLine key={rec.alert_id} rec={rec} />
            ))}
          </ul>
        )}
      </section>
      <p className={`${panel.note} ${panel.section}`}>
        Paper only: one unit from the first price after the firing, with the commission and the
        spread, to its stop, target, horizon or exit condition. Intervals: the mean’s by bootstrap,
        the rates’ by Wilson. A record of what fired, not advice.
      </p>
    </>
  );
}
