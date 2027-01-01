import { useState } from 'react';

import { useLedgerAccounts, type LedgerWait, type LedgerWaitLine } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { amountMark, format, formatFraction, plural } from '../components/formatNumber.ts';
import { useDebounced } from '../components/lab/useDebounced.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { WaitFields } from '../components/WaitFields.tsx';
import planner from '../planner/Planner.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import { LATE } from './bankList.ts';
import { Failed } from './Failed.tsx';
import { gainMoney, holdingId, money, unitPrice, unitsText } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { useWaits } from './useWaits.ts';
import { Warnings } from './Warnings.tsx';

type Day = LedgerWaitLine['days'][number];
type Side = LedgerWaitLine['now'];

const ils = (v: number) => money(v, 'ILS');
const signed = (v: number) => gainMoney(v, 'ILS');
/** Below half an agora: a rounding error of the sums. */
const some = (v: number | null) => v !== null && Math.abs(v) >= 0.005;

/** What is not the same from that day on. */
function changes({ turn, later }: Day, { now }: LedgerWaitLine): string {
  if (turn === 'bought_back') return 'its loss is no longer near a buy';
  const other = some((later.advance ?? 0) - (now.advance ?? 0));
  const advance = other
    ? `its advance is ${advanceText(later)}, not ${advanceText(now)}`
    : `its advance is due only on ${formatDay(later.advance_due ?? '')}`;
  if (turn === 'half') return advance;
  return `in ${String(later.year)}’s tax${other ? `, and ${advance}` : ''}`;
}

const advanceText = (s: Side) => `${ils(s.advance ?? 0)} on ${formatDay(s.advance_due ?? '')}`;

/** What waiting is worth: one amount, or a second one when later gains would use the loss. */
function worthText({ worth, worth_used, put_off }: Day): string {
  const ends = some(worth - worth_used)
    ? `${signed(worth)}, or ${signed(worth_used)}`
    : signed(worth);
  return some(put_off) ? `${ends}, and ${ils(put_off ?? 0)} of interest` : ends;
}

/** The price at which a sale on that day leaves as much as one today. Hide amounts hides it: what
 *  the holding cost can be worked out of it. */
function priceText(even: number | null, { price, currency }: LedgerWaitLine): string {
  if (even === null) return 'None does';
  if (even === 0) return 'Any price';
  if (even === price) return 'Today’s';
  const move = format((100 * (even - price)) / price, 'percent', { signed: true, yours: true });
  return `${money(even, currency)} (${move})`;
}

const pastText = ({ past }: Day) =>
  past === null ? '—' : `${formatFraction(past.share)} of ${format(past.periods, 'count')} periods`;

/**
 * Now, or wait (TX3, ADR 0311): a sale today beside the same sale on the next day that changes its
 * tax, what waiting is worth and how far the price may move until then. It states, and recommends
 * neither; nothing is written. `said`: the warnings the page already shows.
 */
export function NowOrWait({ query, said }: { query: ReturnType<typeof useWaits>; said: string[] }) {
  const names = new Map((useLedgerAccounts().data ?? []).map((a) => [a.id, a.name]));
  const [shown, setShown] = useState<string | null>(null);
  const { data } = query;
  const open = data?.lines.find((x) => holdingId(x) === shown);
  const name = (x: LedgerWaitLine) => `${x.symbol} (${names.get(x.account_id) ?? ''})`;
  return (
    <div aria-busy={query.isFetching}>
      <h3 className={styles.heading}>Now, or wait</h3>
      <div className={styles.bar} data-edits="">
        <WaitFields advance={data?.advances === true} published={data?.rate_pct} />
      </div>
      {query.error !== null ? (
        <Failed error={query.error} />
      ) : data === undefined ? (
        <div className={styles.waitRoom}>
          <Skeleton label="Comparing with the later days…" />
        </div>
      ) : (
        <>
          <Warnings of={data.warnings.filter((w) => !said.includes(w))} />
          {data.lines.length === 0 ? (
            <p className={styles.note}>
              No day within {plural(data.max_days, 'day')} changes what a sale of a whole holding
              leaves by {ils(data.least)} or more, at today&apos;s price.
            </p>
          ) : (
            <>
              <div className={styles.preview}>
                <table className={planner.table} aria-label="Now, or wait">
                  <thead>
                    <tr>
                      <th scope="col">All of</th>
                      <th scope="col">Sold from</th>
                      <th scope="col" className={styles.num}>
                        Waiting is worth
                      </th>
                      <th scope="col" className={styles.num}>
                        Price that leaves the same
                      </th>
                      <th scope="col" className={styles.num}>
                        Moved that far in the past
                      </th>
                      <td />
                    </tr>
                  </thead>
                  <tbody>
                    {data.lines.flatMap((x) =>
                      x.days.map((d) => (
                        <tr key={`${holdingId(x)} ${d.turn}`}>
                          <th scope="row">{name(x)}</th>
                          <td>
                            <span className={planner.wraps}>
                              {formatDay(d.day)}, in {plural(d.days, 'day')}: {changes(d, x)}
                            </span>
                          </td>
                          <td className={styles.num}>{worthText(d)}</td>
                          <td className={styles.num}>{priceText(d.even, x)}</td>
                          <td className={styles.num}>{pastText(d)}</td>
                          <td>
                            <Button
                              size="sm"
                              aria-label={`Both sides of ${name(x)}, ${formatDay(d.day)}`}
                              aria-expanded={shown === holdingId(x)}
                              onClick={() => {
                                setShown(shown === holdingId(x) ? null : holdingId(x));
                              }}
                            >
                              Both sides
                            </Button>
                          </td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </div>
              <Read data={data} />
              {open !== undefined && <Sides key={shown} line={open} name={name(open)} />}
            </>
          )}
        </>
      )}
    </div>
  );
}

/** How to read the table. */
function Read({ data }: { data: LedgerWait }) {
  const bank = useSettingsStore((s) => s.portfolio.bank_year);
  const late = [...new Set(data.lines.filter((x) => x.late).map((x) => x.symbol))];
  const days = data.lines.flatMap((x) => x.days);
  const ends = days.some((d) => some(d.worth - d.worth_used));
  const { inflation_pct: inflation, rate_pct: rate } = data;
  return (
    <>
      <p className={styles.note}>
        What stays after the fee and the tax, a saving in it, less what stays of a sale today; below
        0, waiting costs it. Both at today&apos;s price
        {inflation === 0
          ? ', dollar and index'
          : ` and dollar, with the CPI up ${format(inflation, 'percent')} a year until then`}
        {data.next_income !== null && `, and ${ils(data.next_income)} of income next year`}.{' '}
        {ends &&
          'Two amounts: with no later gain to use the loss, and with just enough of them next year. The price is for the first. '}
        {days.some((d) => d.turn === 'bought_back') &&
          'A day that ends a loss’s nearness to a buy is held against a sale today with that loss refused. '}
        {days.some((d) => some(d.put_off)) &&
          `The interest is of the advance a sale today has too, paid later, at ${format(rate, 'percent')} a year. `}
        {days.some((d) => d.past !== null) &&
          'The past: from each of its daily closes here, how often the price had moved that far, or farther, as many days on. The periods overlap, and what was is not the chance of what comes. '}
        What the money would earn meanwhile is not counted
        {ends && ', nor next year’s dividends, which only a loss sold in their year is set against'}
        .
      </p>
      {late.length > 0 && (
        <p className={styles.warning}>
          A sale of {late.join(', ')} today {LATE[bank]}.
        </p>
      )}
    </>
  );
}

/** A tax, or what a loss saves of it. */
const owed = (tax: number) => (tax < 0 ? `saves ${ils(-tax)}` : ils(tax));

/** One holding, all of it or the units typed: today beside each of its days. */
function Sides({ line, name }: { line: LedgerWaitLine; name: string }) {
  const [typed, setTyped] = useState<string | null>(null);
  const units = useDebounced(typed);
  const ready = typed === null || (Number(typed) > 0 && Number(typed) <= line.held);
  const wanted = units === null || !(Number(units) > 0) ? null : Number(units);
  const query = useWaits({ account_id: line.account_id, symbol: line.symbol }, wanted);
  const x = query.data?.lines[0] ?? line;
  const { days, now } = x;
  const sides: (readonly [Side, Day | null])[] = [
    [now, null],
    ...days.map((d) => [d.later, d] as const),
  ];
  const rows: [string, (side: Side, day: Day | null) => string, boolean?][] = [
    ['Proceeds', (s) => ils(s.gross)],
    ['Fee', (s) => ils(s.fee)],
    ['Tax it adds', (s) => owed(s.tax)],
    ['What stays, a saving in it', (s) => ils(s.stays), true],
  ];
  if (sides.some(([s]) => s.unused >= 0.005)) {
    rows.push(['Loss its year does not use', (s) => ils(Math.max(s.unused, 0))]);
  }
  if (now.advance_due !== null) {
    rows.push(['It adds to the half-year’s advance', advanceText]);
  }
  rows.push(
    ['Last day to sell before it', (_, d) => lastText(d)],
    ['Waiting is worth', (_, d) => (d === null ? '—' : worthText(d)), true],
    ['Price that leaves the same', (_, d) => (d === null ? '—' : priceText(d.even, x))],
  );
  if (days.some((d) => some(d.worth - d.worth_used))) {
    rows.push([
      'The same, with later gains to use the loss',
      (_, d) => (d === null ? '—' : priceText(d.even_used, x)),
    ]);
  }
  rows.push(['Moved that far in the past', (_, d) => (d ? pastSince(d) : '—')]);
  return (
    <section aria-label={`Both sides of ${name}`} aria-busy={query.isFetching}>
      <h4 className={styles.heading}>{name}: today, and later</h4>
      <div className={styles.bar}>
        <label className={styles.field}>
          Units (of {unitsText(line.held)}), the oldest lots first
          <input
            inputMode="decimal"
            data-amount={amountMark(typed ?? line.held)}
            value={typed ?? String(line.held)}
            onChange={(e) => {
              setTyped(e.target.value);
            }}
          />
        </label>
      </div>
      {!ready ? (
        <p className={styles.note}>Type units above 0, up to all you hold.</p>
      ) : query.error !== null ? (
        <Failed error={query.error} />
      ) : (
        <div className={styles.preview}>
          <table className={planner.table} aria-label={`Today, and later: ${name}`}>
            <thead>
              <tr>
                <td />
                <th scope="col" className={styles.num}>
                  Today
                </th>
                {days.map((d) => (
                  <th key={d.turn} scope="col" className={styles.num}>
                    {formatDay(d.day)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map(([label, text, strong]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {sides.map(([side, day]) => (
                    <td key={day?.turn ?? 'now'} className={styles.num}>
                      {strong ? <strong>{text(side, day)}</strong> : text(side, day)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className={styles.note}>
        At {unitPrice(x.price, x.currency)} a unit, today&apos;s.{' '}
        {some(x.at_risk) &&
          `${ils(x.at_risk)} of today’s loss was bought again near it: refused, ${ils(x.now_refused)} stays. `}
        {days.some((d) => d.turn === 'bought_back') &&
          'The day its loss is no longer near a buy is held against that, not against what stays above. '}
        Doing nothing pays no fee and no tax: a gain goes on untaxed, and a loss saves nothing until
        it is sold.
      </p>
    </section>
  );
}

const lastText = (d: Day | null) =>
  d === null ? '—' : d.last === null ? 'Ask your bank' : formatDay(d.last);
const pastSince = (d: Day) =>
  d.past === null ? '—' : `${pastText(d)} since ${formatDay(d.past.since)}`;
