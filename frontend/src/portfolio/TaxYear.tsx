import { useState, type ReactNode } from 'react';

import { useLedgerTaxYear, type LedgerYearPage } from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { plural } from '../components/formatNumber.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import { useNow } from '../components/useNow.ts';
import { Explained } from '../explain/Explained.tsx';
import planner from '../planner/Planner.module.css';
import { FIRST_INCOME_YEAR } from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { LATE } from './bankList.ts';
import { Failed } from './Failed.tsx';
import { money } from './ledgerView.ts';
import { NowOrWait } from './NowOrWait.tsx';
import styles from './Portfolio.module.css';
import {
  bankOf,
  betweenFact,
  carriedPart,
  dueOf,
  freeFact,
  leftFact,
  lossesPart,
  ownOf,
  savingFact,
  surtaxFact,
  unusedFact,
} from './taxYearFacts.ts';
import { useTaxKey } from './useTaxKey.ts';
import { useWaits } from './useWaits.ts';
import { useYearEnd } from './useYearEnd.ts';
import { Warnings } from './Warnings.tsx';

const ils = (v: number) => money(v, 'ILS');
/** Below half an agora: a rounding error of the sums. */
const some = (v: number) => Math.abs(v) >= 0.005;

const VENUES: Record<LedgerYearPage['venues'][number]['venue'], string> = {
  new_york: 'New York',
  tel_aviv: 'Tel Aviv',
  london: 'London',
  europe: 'Elsewhere in Europe',
  crypto: 'Crypto',
  fund: 'An Israeli mutual fund, or no known exchange',
};

/** Goes to a section of this tab. */
function GoTo({ section, children }: { section: string; children: ReactNode }) {
  return (
    <Button
      onClick={() => {
        useUiStore.getState().openRow({ place: 'portfolio', id: section, tab: 'income' });
      }}
    >
      {children}
    </Button>
  );
}

/**
 * One tax year on a page (TX2, ADR 0310): what was realized and what it owes, who takes it, and for
 * this year what could still lower it, what 31 December ends, a sale now beside one later (TX3) and
 * the last day to sell by exchange (TX1). An estimate to read: it recommends no sale and writes nothing. `said`: the warnings the
 * tab already shows.
 */
export function TaxYear({ said = [] }: { said?: string[] }) {
  const [year, setYear] = useState<number | null>(null);
  const today = useNow(60_000).toDateString(); // the last days are counted from it
  const query = useLedgerTaxYear(year, [...useTaxKey(), today]);
  const data = query.data;
  const waits = useWaits();
  // A year that fails leaves the others to choose from.
  const [years, setYears] = useState<number[]>([]);
  if (data !== undefined && data.years !== years) setYears(data.years);
  const open = data !== undefined && data.as_of.startsWith(String(data.year));
  const listed = useYearEnd([], open).data?.warnings ?? []; // what Lowers says too
  return (
    <section className={styles.section} aria-label="The tax year" aria-busy={query.isFetching}>
      <h2 className={styles.heading}>
        {data === undefined ? 'The tax year' : `The tax year ${String(data.year)}`}
        {open && ', so far'} <Badge tone="warning">Estimated</Badge>
      </h2>
      <p className={styles.note}>
        A page to read, not tax advice: it recommends no sale and writes nothing.
      </p>
      {years.length > 1 && (
        <div className={styles.bar}>
          <label className={styles.field}>
            Year
            <select
              value={year ?? years[0]}
              onChange={(e) => {
                setYear(Number(e.target.value));
              }}
            >
              {years.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      {query.error !== null ? (
        <Failed error={query.error} />
      ) : data === undefined ? (
        <div className={styles.yearRoom}>
          <Skeleton label="Reading the tax year…" />
        </div>
      ) : (
        <>
          <Warnings of={data.warnings.filter((w) => !said.includes(w))} />
          <div className={styles.halves}>
            <Made page={data} />
            <Takes page={data} />
          </div>
          {open ? (
            <>
              <div className={styles.halves}>
                <Lowers page={data} />
                <Ends page={data} />
              </div>
              <NowOrWait query={waits} said={[...said, ...data.warnings, ...listed]} />
              <LastDays page={data} />
            </>
          ) : (
            <ul className={styles.list}>
              <Unused page={data} done />
            </ul>
          )}
          <Turned page={data} />
        </>
      )}
    </section>
  );
}

/** What the year's tax is made of. */
function Made({ page }: { page: LedgerYearPage }) {
  const { of, year, income_year: from } = page;
  const rows = [
    ['Gains', of.gains, { number: 'year_gains', year }],
    ['Losses', of.losses, { number: 'year_losses', year }],
    ['Dividends, before tax', of.dividends, { number: 'year_dividends', year }],
    ...(some(of.interest) ? ([['Interest, before tax', of.interest, undefined]] as const) : []),
    ...(some(of.carried_in)
      ? ([['Loss carried into the year', of.carried_in, carriedPart(page)]] as const)
      : []),
  ] as const;
  return (
    <div>
      <h3 className={styles.heading}>What was realized</h3>
      <div className={styles.preview}>
        <table className={planner.table} aria-label="What was realized">
          <tbody>
            {rows.map(([name, value, fact]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td className={styles.num}>
                  <Explained of={some(value) ? fact : undefined} value={Math.abs(value)}>
                    {ils(value)}
                  </Explained>
                </td>
              </tr>
            ))}
            <tr>
              <th scope="row">The year&apos;s tax</th>
              <td className={styles.num}>
                <Explained of={dueOf(page)} value={page.due}>
                  <strong>{ils(page.due)}</strong>
                </Explained>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        With what the dividends{some(of.interest) && ' and the interest'} still owe or get back
        {from === null
          ? year < FIRST_INCOME_YEAR
            ? `, and without the surtax, which is counted from ${FIRST_INCOME_YEAR}`
            : `, and without the surtax: no income is typed for ${year}`
          : `, and the surtax, with your income of ${from}`}
        . <GoTo section="Tax by year">See every step by year</GoTo>{' '}
        {from !== year && year >= FIRST_INCOME_YEAR && (
          <Button
            data-edits=""
            onClick={() => {
              useUiStore.getState().openSettingsSection('tax');
            }}
          >
            Type your income of {year}
          </Button>
        )}
      </p>
      {of.unknown > 0 && (
        <p className={styles.warning}>
          {plural(of.unknown, 'sale')} with no shekel cost or rate left out: the year&apos;s tax is
          not whole.
        </p>
      )}
      {of.more_without >= 0.005 && (
        <p className={styles.warning}>
          {ils(of.more_without)} more tax if the losses at risk, bought again near their sale, are
          refused.
        </p>
      )}
    </div>
  );
}

/** Who takes the year's tax: each bank, the user, and what only a yearly return settles. */
function Takes({ page }: { page: LedgerYearPage }) {
  const { banks, own, between } = page;
  const surtax = some(page.of.surtax ?? 0);
  const assumed = [...banks.filter((b) => b.assumed).map((b) => b.name), ...own.assumed];
  return (
    <div>
      <h3 className={styles.heading}>Who takes it</h3>
      <div className={styles.preview}>
        <table className={planner.table} aria-label="Who takes the year's tax">
          <thead>
            <tr>
              <th scope="col">Account</th>
              <th scope="col" className={styles.num}>
                Its tax
              </th>
              <th scope="col" className={styles.num}>
                In your ledger
              </th>
              <th scope="col" className={styles.num}>
                Left for you
              </th>
            </tr>
          </thead>
          <tbody>
            {banks.map((b) => (
              <tr key={b.account_id}>
                <th scope="row">
                  <span className={planner.wraps}>{b.name}: withheld by the bank, about</span>
                </th>
                <td className={styles.num}>
                  <Explained of={bankOf(page, b.account_id)} value={b.tax}>
                    {ils(b.tax)}
                  </Explained>
                </td>
                <td className={styles.num}>{ils(b.recorded)}</td>
                <td className={styles.num}>—</td>
              </tr>
            ))}
            <tr>
              <th scope="row">
                <span className={planner.wraps}>
                  {own.accounts.length > 0
                    ? `${own.accounts.join(', ')}: no tax withheld${surtax ? ', with the surtax of every account' : ''}`
                    : surtax
                      ? 'The surtax, which no bank withholds'
                      : 'Accounts with no tax withheld'}
                </span>
              </th>
              <td className={styles.num}>
                <Explained of={ownOf(page)} value={own.tax}>
                  {ils(own.tax)}
                </Explained>
              </td>
              <td className={styles.num}>{ils(own.recorded + own.advances)}</td>
              <td className={styles.num}>
                <Explained of={leftFact(page)} value={own.left}>
                  <strong>{ils(own.left)}</strong>
                </Explained>
              </td>
            </tr>
            {some(between) && (
              <tr>
                <th scope="row">Only in a yearly return</th>
                <td className={styles.num}>
                  <Explained of={betweenFact(page)} value={between}>
                    {ils(between)}
                  </Explained>
                </td>
                <td className={styles.num}>—</td>
                <td className={styles.num}>—</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        {banks.length > 0 &&
          'A bank closes its own account’s year: hold its line against the bank’s own figure. '}
        {own.left <= -0.005 &&
          'Below 0, more tax is dated in the year than it owes: a tax row counts by its day, also one that paid another year. '}
        {some(between) &&
          'Only in a yearly return: one account’s losses against another’s gains and dividends, and an earlier year’s loss against gains. No bank does that. '}
        {assumed.length > 0 && `By their currency, not set in Fees & tax: ${assumed.join(', ')}. `}
        {own.accounts.length > 0 && <GoTo section="Tax papers">See the tax papers</GoTo>}
      </p>
    </div>
  );
}

/** What could still lower it: the year-end list's own sums, and the two ends of doing nothing. */
function Lowers({ page }: { page: LedgerYearPage }) {
  const query = useYearEnd();
  const data = query.data;
  const all = data?.together;
  const bank = useSettingsStore((s) => s.portfolio.bank_year);
  return (
    <div>
      <h3 className={styles.heading}>What could still lower it</h3>
      {query.error !== null ? (
        <Failed error={query.error} />
      ) : data === undefined || all === undefined ? (
        <Skeleton label="Reading the year-end list…" />
      ) : all.count === 0 ? (
        <p className={styles.note}>
          No holding would lower it by {ils(data.min_saving)} or more, and by more than its fee, if
          all of it were sold today.
        </p>
      ) : (
        <ul className={styles.list}>
          <li>
            {plural(all.count, 'holding')} at a loss, sold today, would take{' '}
            <Explained of={savingFact(page, all.saving)} value={all.saving}>
              <strong>{ils(all.saving)}</strong>
            </Explained>{' '}
            off this year&apos;s tax.
            {some(all.saving - all.saving_without) &&
              ` ${ils(all.saving_without)} if the loss at risk is refused.`}
          </li>
          {data.late_symbols.length > 0 && (
            <li className={styles.warning}>
              A sale of {data.late_symbols.join(', ')} today {LATE[bank]}.
            </li>
          )}
          <li>
            Doing nothing costs at most {ils(all.saving)}: a loss not sold stays yours. Sold in a
            later year, it saves once it meets gains, or dividends of that year; with none, it never
            does.
          </li>
          {all.dividends >= 0.005 && (
            <li>
              Of it, {ils(all.dividends)} is tax of this year&apos;s dividends. Only a loss sold by
              31 December returns it: one carried on is set against gains alone.
            </li>
          )}
        </ul>
      )}
      {data !== undefined && (
        <>
          <Warnings of={data.warnings.filter((w) => !page.warnings.includes(w))} />
          <GoTo section="Year-end list">See the year-end list</GoTo>
        </>
      )}
    </div>
  );
}

/** What nothing used of the year's losses, and what becomes of it: `done`, the year is over. */
function Unused({ page, done = false }: { page: LedgerYearPage; done?: boolean }) {
  const { set_off, carry: carries } = useSettingsStore((s) => s.planner.losses);
  const { unused_own: own, unused_carried: carried } = page;
  const year = String(page.year);
  if (!some(own) && !some(carried)) {
    return <li>No loss {done ? 'was left unused' : 'is waiting to be used'}.</li>;
  }
  if (!set_off) {
    return (
      <li>
        <strong>{ils(own)}</strong> of losses are not counted: Settings › Tax sets no loss against
        gains.
      </li>
    );
  }
  return (
    <>
      {some(own) && (
        <li>
          <Explained
            of={unusedFact('Of this year’s losses, not used', lossesPart(page), own)}
            value={own}
          >
            <strong>{ils(own)}</strong>
          </Explained>{' '}
          of {done ? `${year}’s losses were` : 'this year’s losses are'} not used.{' '}
          {done
            ? `With a yearly return filed for ${year}, they go on to later gains; with none, they ended on 31 December.`
            : `If you file a yearly return for ${year}, they go on to later gains; if not, they end on 31 December.`}
        </li>
      )}
      {some(carried) && (
        <li>
          <Explained
            of={unusedFact('Of the loss carried in, not used', carriedPart(page), carried)}
            value={carried}
          >
            <strong>{ils(carried)}</strong>
          </Explained>{' '}
          of the loss carried into {year} {done ? 'were' : 'are'} not used. They go on, if a return
          was filed for the year each was made in.
        </li>
      )}
      {!carries && (
        <li>Settings › Tax carries no loss on, so the later years here count none of it.</li>
      )}
    </>
  );
}

/** What the year still has room for, and what 31 December ends. */
function Ends({ page }: { page: LedgerYearPage }) {
  const { free_gain: free, free_gain_abroad: abroad, surtax_room: room } = page;
  const set_off = useSettingsStore((s) => s.planner.losses.set_off);
  const waiting = set_off && (some(page.unused_own) || some(page.unused_carried));
  return (
    <div>
      <h3 className={styles.heading}>Until 31 December</h3>
      <ul className={styles.list}>
        <Unused page={page} />
        {free !== null && abroad !== null && (waiting || some(abroad)) && (
          <li>
            {free < 1 && abroad < 1 ? (
              'A gain would be taxed from its first shekel: it takes back a loss that already returned tax on dividends.'
            ) : (
              <>
                A gain of up to{' '}
                <Explained of={freeFact(free)} value={free}>
                  <strong>{ils(free)}</strong>
                </Explained>{' '}
                would add no tax
                {Math.abs(free - abroad) >= 1 && (
                  <>
                    , and one from abroad of up to{' '}
                    <Explained of={freeFact(abroad)} value={abroad}>
                      <strong>{ils(abroad)}</strong>
                    </Explained>
                  </>
                )}
                .
              </>
            )}
          </li>
        )}
        {room !== null && (
          <li>
            <Explained of={surtaxFact(room)} value={room.left}>
              <strong>{ils(Math.abs(room.left))}</strong>
            </Explained>{' '}
            {room.left > 0
              ? 'of income left until the surtax, 3% of what is above'
              : 'above the threshold of the surtax, which is 3% of it: above'}{' '}
            {ils(room.threshold)} a year, with the income in Settings › Tax.
            {room.capital > room.threshold &&
              ' The gains, dividends and interest pass it alone, and pay 2% more of what is above it.'}
          </li>
        )}
      </ul>
    </div>
  );
}

const BY_BANK: Record<LedgerYearPage['bank_year'], string> = {
  unknown:
    'Until the last day a sale also settles inside the year. No official text was found on whether the trade or the settlement decides: ask your bank, and set its answer.',
  trade:
    'Your bank counts a sale by the day of the trade, so the last day is the last one each exchange is open.',
  settlement:
    'Your bank counts a sale by the day it settles, so the last day is the last one that settles inside the year.',
};

/** The last day to sell in the year, by where each holding is sold (TX1). */
function LastDays({ page }: { page: LedgerYearPage }) {
  const { bank_year: bank, venues } = page;
  const trade = bank === 'trade';
  const last = (day: string) => `${formatDay(day)}${day < page.as_of ? ', past' : ''}`;
  return (
    <>
      <h3 className={styles.heading}>The last day to sell in {page.year}</h3>
      <div className={styles.preview}>
        <table className={planner.table} aria-label="The last day to sell in the year">
          <thead>
            <tr>
              <th scope="col">Sold in</th>
              <th scope="col">Last day</th>
              <th scope="col">It settles</th>
              {bank === 'unknown' && <th scope="col">Last day of trading</th>}
              <th scope="col">You hold there</th>
            </tr>
          </thead>
          <tbody>
            {venues.map(({ venue, symbols, days }) => (
              <tr key={venue}>
                <th scope="row">{VENUES[venue]}</th>
                {days === null ? (
                  <td colSpan={bank === 'unknown' ? 3 : 2}>Ask your bank</td>
                ) : (
                  <>
                    <td>{last(trade ? days.trade : days.safe)}</td>
                    <td>{formatDay(trade ? days.trade_settles : days.safe_settles)}</td>
                    {bank === 'unknown' && <td>{last(days.trade)}</td>}
                  </>
                )}
                <td>{symbols.join(', ') || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        {BY_BANK[bank]} By each exchange&apos;s own holidays
        {venues.some((v) => v.venue === 'europe') &&
          '; elsewhere in Europe by weekdays alone, its holidays are not checked'}
        . A fund&apos;s order has its own hour and day.{' '}
        <Button
          data-edits=""
          onClick={() => {
            useUiStore.getState().openSettingsSection('tax');
          }}
        >
          {bank === 'unknown' ? 'Set your bank’s answer' : 'Change your bank’s answer'}
        </Button>
      </p>
    </>
  );
}

/** Sales of the year that settled only in the next one; a mutual fund's of December may have. */
function Turned({ page }: { page: LedgerYearPage }) {
  const { year, turned } = page;
  return (
    <>
      <Sales of={turned.filter((t) => t.settles !== null)}>
        Sold in {year}, to settle in {year + 1}:{' '}
        {page.bank_year === 'settlement'
          ? `your bank reports these in ${String(year + 1)}, and ChartLab counts them here.`
          : 'ask your bank which year it reports these in. ChartLab counts them here.'}
      </Sales>
      <Sales of={turned.filter((t) => t.settles === null)}>
        A mutual fund, or a security whose exchange is not known, settles by its own terms: ask your
        bank which year it reports these sales of December {year} in. ChartLab counts them here.
      </Sales>
    </>
  );
}

function Sales({ of, children }: { of: LedgerYearPage['turned']; children: ReactNode }) {
  if (of.length === 0) return null;
  return (
    <>
      <p className={styles.warning}>{children}</p>
      <ul className={styles.list}>
        {of.map((t) => (
          <li key={`${t.day} ${t.symbol} ${t.account}`}>
            {t.symbol} in {t.account}, sold on {formatDay(t.day)}
            {t.settles !== null && `, settlement on ${formatDay(t.settles)}`}
          </li>
        ))}
      </ul>
    </>
  );
}
