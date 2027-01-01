import { useState } from 'react';

import {
  useLedgerAccounts,
  useLedgerHoldings,
  type LedgerHoldingKey,
  type LedgerYearEnd,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { format, plural } from '../components/formatNumber.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import planner from '../planner/Planner.module.css';
import type { BankYear } from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { BankChecks } from './BankChecks.tsx';
import { LATE } from './bankList.ts';
import { holdingId, money, nearSale, unitsText } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { useYearEnd } from './useYearEnd.ts';

const ils = (v: number) => money(v, 'ILS');

/**
 * The year-end list (RM2, ADR 0222): the holdings at a loss, what selling each whole one today
 * takes off this year's tax, what the checked ones take off together, and why the others save
 * nothing. A list to read: a check box keeps nothing and sells nothing, and no replacement is
 * named. `said`: the warnings the tab already shows.
 */
export function YearEndList({ said = [] }: { said?: string[] }) {
  const [leftOut, setLeftOut] = useState<LedgerHoldingKey[]>([]);
  const query = useYearEnd(leftOut);
  const data = query.data;
  return (
    <section className={styles.section} aria-label="Year-end list" aria-busy={query.isFetching}>
      <h2 className={styles.heading}>
        Losses that would lower this year&apos;s tax <Badge tone="warning">Estimated</Badge>
      </h2>
      {query.error !== null ? (
        <Failed error={query.error} />
      ) : data === undefined ? (
        <Skeleton label="Reading the year-end list…" />
      ) : (
        <>
          <Days data={data} />
          <Warnings of={data.warnings.filter((w) => !said.includes(w))} />
          {data.lines.length === 0 ? (
            <p className={styles.note}>
              No holding would lower {data.year}&apos;s tax by {ils(data.min_saving)} or more if all
              of it were sold today.
            </p>
          ) : (
            <Lines data={data} leftOut={leftOut} onChange={setLeftOut} />
          )}
          {data.nothing.length > 0 && (
            <Nothing rows={data.nothing} counted={data.bought_back !== 'exclude'} />
          )}
          <BankChecks year={data.year} />
          <p className={styles.note}>
            A list to read, not advice: it names no replacement, and nothing is sold or saved. The
            assessing officer may disregard a sale when improperly lowering tax is one of its main
            purposes (section 86).{' '}
            {data.bought_back !== 'count' &&
              `Bought again ${nearSale(data.bought_back_days)}, before or after it and in any of your accounts, its loss is ${
                data.bought_back === 'mark' ? 'marked at risk' : 'not counted'
              }: the days are your own caution (Settings › Tax), the law names none.`}
          </p>
        </>
      )}
    </section>
  );
}

const IN_TIME: Record<BankYear, string> = {
  unknown: 'also settles inside the year',
  trade: 'is traded inside the year, by which your bank counts it',
  settlement: 'settles inside the year, by which your bank counts it',
};

/** How long is left, and the last day that is in the year by the bank's answer (TX1). */
function Days({ data }: { data: LedgerYearEnd }) {
  const safe = formatDay(data.safe_day);
  const { slow } = data;
  const bank = useSettingsStore((s) => s.portfolio.bank_year);
  return (
    <p className={data.late || slow?.late === true ? styles.warning : styles.note}>
      {data.days_left === 0
        ? 'Today is 31 December.'
        : `${plural(data.days_left, 'day')} to 31 December.`}{' '}
      A sale counts here in the year of its trade.{' '}
      {data.late ? `After ${safe} it ${LATE[bank]}` : `Until ${safe} it ${IN_TIME[bank]}`}
      {slow !== null &&
        `; ${slow.symbols.join(', ')} ${slow.late ? 'after' : 'only until'} ${formatDay(slow.safe_day)}`}
      .{' '}
      {bank === 'unknown' &&
        'No official text was found on whether the trade or the settlement decides. '}
    </p>
  );
}

function Lines({
  data,
  leftOut,
  onChange,
}: {
  data: LedgerYearEnd;
  leftOut: LedgerHoldingKey[];
  onChange: (next: LedgerHoldingKey[]) => void;
}) {
  const name = useAccountNames();
  const out = new Set(leftOut.map(holdingId));
  const risk = data.lines.some((x) => x.at_risk > 0);
  const counted = data.bought_back !== 'exclude';
  const all = data.together;
  return (
    <>
      <table className={planner.table} aria-label="Losses that would lower this year's tax">
        <thead>
          <tr>
            <th scope="col">Together</th>
            <th scope="col">Account</th>
            <th scope="col">Symbol</th>
            <th scope="col" className={styles.num}>
              Units
            </th>
            <th scope="col" className={styles.num}>
              Value
            </th>
            <th scope="col" className={styles.num}>
              Loss
            </th>
            <th scope="col" className={styles.num}>
              Fee
            </th>
            <th scope="col" className={styles.num}>
              Tax it saves alone
            </th>
            {risk && <th scope="col">Bought again</th>}
            <td />
          </tr>
        </thead>
        <tbody>
          {data.lines.map((x) => {
            const id = holdingId(x);
            return (
              <tr key={id}>
                <td>
                  <input
                    type="checkbox"
                    aria-label={`Count ${x.symbol} (${name(x.account_id)}) in the joint saving`}
                    checked={!out.has(id)}
                    onChange={(event) => {
                      onChange(
                        event.target.checked
                          ? leftOut.filter((k) => holdingId(k) !== id)
                          : [...leftOut, { account_id: x.account_id, symbol: x.symbol }],
                      );
                    }}
                  />
                </td>
                <td>{name(x.account_id)}</td>
                <th scope="row">{x.symbol}</th>
                <td className={styles.num}>{unitsText(x.units)}</td>
                <td className={styles.num}>{ils(x.value)}</td>
                <td className={styles.num}>{ils(x.loss)}</td>
                <td className={styles.num}>{ils(x.fee)}</td>
                <td className={styles.num}>{ils(x.saving)}</td>
                {risk && (
                  <td>
                    {x.at_risk > 0 && (
                      <>
                        <Badge tone="warning">{counted ? 'Loss at risk' : 'Not counted'}</Badge>{' '}
                        {ils(x.at_risk)}
                        {counted && `; saves ${ils(x.saving_without)} without it`}
                      </>
                    )}
                  </td>
                )}
                <td>
                  <Simulate row={x} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p role="status" aria-label="The checked ones together">
        <strong>
          {format(all.count, 'count')} together would save {ils(all.saving)} of {data.year}&apos;s
          tax
        </strong>
        , for {ils(all.fees)} in fees. Of their loss of {ils(all.loss)}, {ils(all.used)} is used
        this year and {ils(all.left)} is{' '}
        {data.carries ? 'carried on to later years' : 'not counted'}.
        {counted &&
          all.saving - all.saving_without >= 0.005 &&
          ` ${ils(all.saving_without)} if the loss at risk is refused.`}
      </p>
      <LotNotes rows={data.lines} counted={counted} />
    </>
  );
}

function Nothing({ rows, counted }: { rows: LedgerYearEnd['nothing']; counted: boolean }) {
  const name = useAccountNames();
  return (
    <>
      <h3 className={styles.heading}>Down, but no tax saved</h3>
      <table className={planner.table} aria-label="Down, but no tax saved">
        <thead>
          <tr>
            <th scope="col">Account</th>
            <th scope="col">Symbol</th>
            <th scope="col" className={styles.num}>
              Below its cost
            </th>
            <th scope="col">Why</th>
            <td />
          </tr>
        </thead>
        <tbody>
          {rows.map((x) => (
            <tr key={holdingId(x)}>
              <td>{name(x.account_id)}</td>
              <th scope="row">{x.symbol}</th>
              <td className={styles.num}>{x.fall > 0 ? ils(x.fall) : '—'}</td>
              <td>{datesIn(x.reason)}</td>
              <td>
                <Simulate row={x} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <LotNotes rows={rows} counted={counted} />
    </>
  );
}

/** The lots at a loss of a holding that also has others: what they alone would save, what it takes
 *  to sell them, and what of their loss was bought again. */
function LotNotes({
  rows,
  counted,
}: {
  rows: LedgerYearEnd['lines'] | LedgerYearEnd['nothing'];
  counted: boolean;
}) {
  const name = useAccountNames();
  const notes = rows.flatMap(({ account_id, symbol, lots }) =>
    lots === null ? [] : [{ id: holdingId({ account_id, symbol }), account_id, symbol, lots }],
  );
  if (notes.length === 0) return null;
  return (
    <ul className={styles.list}>
      {notes.map(({ id, account_id, symbol, lots }) => (
        <li key={id}>
          {symbol} ({name(account_id)}): its {lots.oldest ? 'oldest' : 'newer'}{' '}
          {unitsText(lots.units)} units hold a loss of {ils(lots.loss)}. Alone they would save{' '}
          {ils(lots.saving)}
          {lots.oldest
            ? ': a sale takes the oldest first, so try that many in the simulator.'
            : ', only if you prove to the assessing officer that they are the ones sold (regulation 5 of 2002); otherwise the oldest are sold first, as in the simulator.'}
          {lots.at_risk > 0 &&
            (counted
              ? ` Loss at risk: ${ils(lots.at_risk)} was bought again near today; without it they save ${ils(lots.saving_without)}.`
              : ` Another ${ils(lots.at_risk)} was bought again near today and is not counted.`)}
        </li>
      ))}
    </ul>
  );
}

/** The sale simulator on this holding (part of it, another price, January). */
function Simulate({ row }: { row: LedgerHoldingKey }) {
  const held = useLedgerHoldings().data?.holdings.find((h) => holdingId(h) === holdingId(row));
  if (held === undefined) return null;
  return (
    <Button
      data-edits=""
      size="sm"
      aria-label={`Simulate sale of ${row.symbol}`}
      onClick={() => {
        useUiStore.getState().openSale({ symbol: held.chart_symbol, row: holdingId(row) });
      }}
    >
      Simulate sale
    </Button>
  );
}

function useAccountNames() {
  const accounts = useLedgerAccounts().data ?? [];
  return (id: number) => accounts.find((a) => a.id === id)?.name ?? '';
}
