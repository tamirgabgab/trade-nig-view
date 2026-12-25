import type { LedgerCurrency, LedgerPerformance } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { MONTHS } from '../components/dateSettings.ts';
import { calendarYears } from '../components/dayReturns.ts';
import { format } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { DateField } from '../components/DateField.tsx';
import { useUiStore } from '../store/uiStore.ts';
import { YearSquares } from '../components/YearSquares.tsx';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { gainMoney } from './ledgerView.ts';
import { monthReturns, portfolioDays, type PortfolioDay } from './portfolioDays.ts';
import styles from './Portfolio.module.css';

const openDay = (day: string) => {
  useUiStore.getState().openPage('day', day);
};

/** A day this big colours its square fully: a portfolio moves less than a symbol. */
const FULL = 0.02;

const percent = (value: number | null) => format(value, 'fraction', { signed: true });

/**
 * The portfolio's days (WV5, ADR 0268): a year of squares coloured by the day's time-weighted
 * return, so a deposit colours nothing, with each month's return under them. A click on a day, or
 * its date in the field, opens its page (WV6).
 */
export function DayByDay({
  data,
  currency,
}: {
  data: LedgerPerformance;
  currency: LedgerCurrency;
}) {
  const weekStart = useSettingsStore((s) => s.dates.weekStart);
  const picked = usePortfolioScope((s) => s.year);
  const today = localToday();
  const all = portfolioDays(data, today);
  const yearOf = (d: PortfolioDay) => Number(d.date.slice(0, 4));
  const years = [...new Set(all.map(yearOf))].reverse();
  const year = picked !== null && years.includes(picked) ? picked : years[0];
  // A year at a time: `calendarYears` stops at two years of days.
  const grid = calendarYears(
    all.filter((d) => yearOf(d) === year),
    weekStart,
  );
  const only = grid?.years[0];
  if (year === undefined || grid === null || only === undefined) return null;
  const months = monthReturns(data, year, today);
  // A day a balance was typed in may hold months: it is not the year's best or worst.
  const ranked = only.cells
    .flatMap(({ day: d }) => (d.balance || !d.ret ? [] : [{ ret: d.ret, on: formatDay(d.date) }]))
    .sort((a, b) => a.ret - b.ret);
  const worst = ranked[0];
  const best = ranked.at(-1);
  const up = ranked.filter((d) => d.ret > 0).length;
  const summary =
    best === undefined || worst === undefined
      ? only.cells.some((c) => c.day.ret)
        ? 'Only a day with a typed balance moved'
        : 'No day moved'
      : `Days up ${format(up, 'count')}, down ${format(ranked.length - up, 'count')}; best ${percent(best.ret)} on ${best.on}, worst ${percent(worst.ret)} on ${worst.on}`;
  const byMonth = months.flatMap((r, m) =>
    r === null ? [] : [`${MONTHS[m] ?? ''} ${percent(r)}`],
  );
  return (
    <section className={styles.section} aria-label="Day by day">
      <h2 className={styles.heading}>Day by day</h2>
      <YearSquares
        year={only}
        rows={grid.rows}
        sundayFirst={grid.sundayFirst}
        full={FULL}
        label={`The portfolio's days in ${String(year)}: ${summary}. By month: ${byMonth.join(', ')}`}
        value={(d) => d.ret}
        title={(d) =>
          `${formatDay(d.date)}: ${percent(d.ret)} (${gainMoney(d.made, currency)})${d.balance ? ', with what a balance typed on this day corrected' : ''}`
        }
        marked={(d) => d.balance}
        onPick={(d) => {
          openDay(d.date);
        }}
        months={months}
        caption={
          years.length > 1 ? (
            <select
              aria-label="Year"
              value={year}
              onChange={(e) => {
                usePortfolioScope.setState({ year: Number(e.target.value) });
              }}
            >
              {years.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          ) : (
            year
          )
        }
      />
      <div className={styles.bar}>
        <label className={styles.field}>
          Open a day
          <DateField label="Open a day" value="" onChange={openDay} max={today} />
        </label>
      </div>
      <p className={styles.note}>
        {summary}. Green up, red down, full colour at 2%; hover a day for its amount, click it for
        its page. Deposits and withdrawals are left out.
        {only.cells.some((c) => c.day.balance) &&
          ' A framed day had a balance typed in: it can hold the gain of months, so it is not the best or the worst.'}{' '}
        Under the squares, each month’s return.
      </p>
    </section>
  );
}
