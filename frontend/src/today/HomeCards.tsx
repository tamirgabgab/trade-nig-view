import { useQuery } from '@tanstack/react-query';
import { useState, type ReactNode } from 'react';

import type { CalendarEvent } from '../api/calendar.ts';
import {
  performanceQuery,
  useLedgerGoals,
  useLedgerOverview,
  type LedgerGoal,
  type LedgerOverview,
} from '../api/ledger.ts';
import { POLL_MS, type Today } from '../api/today.ts';
import { eventText, monthsAhead, unknownDays } from '../calendar/events.ts';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { EquityChart } from '../components/EquityChart.tsx';
import { localToday } from '../components/lessonsView.ts';
import { format, formatFraction, inColor, plural } from '../components/formatNumber.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { Explained } from '../explain/Explained.tsx';
import { DayCell } from '../portfolio/DayCell.tsx';
import { Failed } from '../portfolio/Failed.tsx';
import { dayFacts } from '../portfolio/holdingRows.tsx';
import { DEFAULT_BENCHMARK, growthLines, money } from '../portfolio/ledgerView.ts';
import { useEmployerKey } from '../portfolio/useEmployer.ts';
import { TODAY_SPANS } from '../store/generalSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useTodayLayout } from './cards.ts';
import { showOnChart } from '../components/showOnChart.ts';
import { Row } from './Row.tsx';
import { eventKey } from './upcoming.ts';
import styles from './Today.module.css';

const ui = useUiStore.getState;

/** What a card shows before there is anything to show, and where it is added. */
function Nothing({ children, label, go }: { children: string; label: string; go: () => void }) {
  return (
    <p className={styles.nothing}>
      {children}{' '}
      <Button data-edits="" size="sm" onClick={go}>
        {label}
      </Button>
    </p>
  );
}

/** The portfolio's last session in one line (QW5): its change, as the page's headline has it, and
 *  the holding that moved it most, by shekels. Null: nothing held had a session. */
function sessionLine({ total, holdings }: LedgerOverview): ReactNode {
  if (total.closes_to === null) return null;
  const real = holdings.filter((h) => h.weight_pct !== null); // a Model's is in no total
  const moved = [...new Set(real.map((h) => h.symbol))].map((symbol) => ({
    symbol,
    ...dayFacts(
      `Day’s change of ${symbol}`,
      real.filter((h) => h.symbol === symbol),
    ),
  }));
  const [most] = moved.sort((a, b) => Math.abs(b.of.value) - Math.abs(a.of.value));
  return (
    <Row
      title="Open the portfolio"
      go={() => {
        ui().openPage('portfolio', 'holdings');
      }}
    >
      <span className={styles.session}>
        {formatDay(total.closes_to)}:{' '}
        <DayCell day={total.day} of={{ number: 'day' }} percent={{ number: 'day_pct' }} />
        {most !== undefined && most.of.value !== 0 && (
          <>
            , {most.symbol} moved it most:{' '}
            <DayCell day={most.day} of={most.of} percent={most.percent} />
          </>
        )}
      </span>
    </Row>
  );
}

const MONTHS = { '1M': 1, '1Y': 12 };

/** The value in shekels against the money put in, or the growth beside the benchmark's: the
 *  Performance tab's own numbers over the last month, the last year or all of it. */
function ValueChart() {
  const [{ chart, span }, change] = useTodayLayout();
  const zone = useDisplayTimeZone();
  const { data, error } = useQuery({
    ...performanceQuery(null, 'ILS', DEFAULT_BENCHMARK),
    refetchInterval: POLL_MS,
  });
  if (data === undefined) {
    return error === null ? (
      <Skeleton label="Reading the performance…" />
    ) : (
      <Failed error={error} />
    );
  }
  // A transaction typed ahead takes the days past today: they have not come.
  const today = localToday();
  const past = data.days.filter((d) => d <= today);
  const last = past.at(-1);
  if (last === undefined) return null;
  const from = span === 'All' ? 0 : past.findIndex((d) => d >= monthsAhead(last, -MONTHS[span]));
  const upTo = {
    ...data,
    days: past,
    growth: data.growth.slice(0, past.length),
    benchmark_growth: data.benchmark_growth.slice(0, past.length),
  };
  return (
    <>
      <div className={styles.controls}>
        <SegmentedControl
          label="What the chart shows"
          options={[
            { value: 'value', label: 'Value' },
            {
              value: 'growth',
              label: 'Growth',
              title: `Beside ${data.benchmark ?? DEFAULT_BENCHMARK}`,
            },
          ]}
          value={chart}
          onChange={(next) => {
            change({ chart: next });
          }}
        />
        <SegmentedControl
          label="How far back"
          options={TODAY_SPANS.map((s) => ({ value: s, label: s }))}
          value={span}
          onChange={(next) => {
            change({ span: next });
          }}
        />
      </div>
      <EquityChart
        key={`${chart} ${span}`}
        time={past.slice(from)}
        {...(chart === 'value'
          ? {
              equity: data.value.slice(from, past.length),
              held: data.invested.slice(from, past.length),
              heldLabel: 'Put in',
              label: 'Value (ILS)',
            }
          : { ...growthLines(upTo, from), label: 'Portfolio', unit: 'number' })}
        split={null}
        capital={100}
        height={150}
        zone={zone}
        subject="portfolio"
        drawdown={false}
        controls={false}
      />
      {past.length < data.days.length && (
        <p className={styles.muted}>
          The value above counts a transaction typed ahead; the chart ends today.
        </p>
      )}
    </>
  );
}

/** The real portfolio now: its value, its last session and its way here. */
export function PortfolioNow() {
  const { data, error } = useLedgerOverview(POLL_MS);
  if (data === undefined) {
    return error === null ? <Skeleton label="Reading the portfolio…" /> : <Failed error={error} />;
  }
  if (Object.keys(data.accounts).length === 0) {
    return (
      <Nothing
        label="Add an account"
        go={() => {
          ui().setView('portfolio');
        }}
      >
        No portfolio yet.
      </Nothing>
    );
  }
  const { value } = data.total;
  return (
    <>
      <p className={styles.total}>
        <Explained of={{ number: 'value' }} value={value}>
          {inColor(money(value, 'ILS'))}
        </Explained>
      </p>
      <ul className={styles.rows}>{sessionLine(data)}</ul>
      <ValueChart />
    </>
  );
}

/** An event a row: a symbol's opens its chart, a market's its month in the calendar. */
export function EventRows({ events }: { events: readonly CalendarEvent[] }) {
  return events.map((e) => (
    <Row
      key={eventKey(e)}
      title={e.symbol === null ? 'Open this day in the calendar' : `Open ${symbolName(e.symbol)}`}
      go={() => {
        if (e.symbol === null) ui().openRow({ place: 'calendar', id: e.date.slice(0, 7) });
        else showOnChart(e.symbol);
      }}
    >
      <span className={styles.main}>{eventText(e)}</span>
      <span className={styles.muted}>{formatDay(e.date)}</span>
    </Row>
  ));
}

/** Coming up lists the nearest, and the rest on a click. */
const SHOWN = 8;

/** What is ahead of the holdings and the market: the nearest events, the rest, and what is not
 *  known of these days. */
export function ComingUp({ of }: { of: Today['upcoming'] }) {
  const { events, pending, not_covered, known, start, end } = of;
  const [all, setAll] = useState(false);
  const more = events.length - SHOWN;
  const unknown = unknownDays(known, start, end);
  return (
    <>
      <ul className={styles.rows}>
        <EventRows events={all ? events : events.slice(0, SHOWN)} />
      </ul>
      {events.length === 0 && (
        <p className={styles.nothing}>Nothing until {formatDay(end)} for what you hold.</p>
      )}
      {more > 0 && (
        <p className={styles.note}>
          <button
            type="button"
            className={styles.link}
            aria-expanded={all}
            onClick={() => {
              setAll(!all);
            }}
          >
            {all ? 'Show the nearest only' : `Show ${format(more, 'count')} more`}
          </button>{' '}
          until {formatDay(end)}
        </p>
      )}
      {not_covered.length > 0 && (
        <p className={styles.note}>No dates are read for {not_covered.join(', ')}.</p>
      )}
      {pending.length > 0 && (
        <p className={styles.note}>
          Still reading the dates of {pending.map(symbolName).join(', ')}.
        </p>
      )}
      {unknown !== null && <p className={styles.note}>{unknown}</p>}
    </>
  );
}

function GoalRow({ goal }: { goal: LedgerGoal }) {
  const { outlook, reason } = goal;
  return (
    <Row
      title="Open the goals"
      go={() => {
        ui().openPage('portfolio', 'goals');
      }}
    >
      <span className={styles.goal}>
        <span className={styles.goalName}>{goal.name}</span>
        <span>
          {money(goal.value, 'ILS')} of {money(goal.amount, 'ILS')}
        </span>
        <span className={styles.muted}>
          by {formatDay(goal.day)}
          {outlook !== null &&
            `, ${outlook.months === 0 ? 'under a month' : plural(outlook.months, 'month')} left`}
        </span>
        {reason !== null && <span className={styles.urgent}>Not computed: {datesIn(reason)}</span>}
      </span>
      {outlook !== null && (
        <span className={styles.odds} title="The odds by history, as the Goals tab has them">
          {formatFraction(outlook.history.reached)}
        </span>
      )}
    </Row>
  );
}

/** The odds are drawn anew at each read: less often than the rest of the page. */
const GOALS_MS = 10 * POLL_MS;

/** Each dated goal in one row: its odds by history, what serves it and the time left. */
export function GoalsNow() {
  const { goal_odds_pct, goal_real_pct } = useSettingsStore((s) => s.portfolio);
  const settings = [...useEmployerKey(), goal_odds_pct, goal_real_pct];
  const { data, error } = useLedgerGoals(settings, GOALS_MS);
  if (data === undefined) {
    return error === null ? <Skeleton label="Reading the goals…" /> : <Failed error={error} />;
  }
  if (data.goals.length === 0) {
    return (
      <Nothing
        label="Add a goal"
        go={() => {
          ui().openPage('portfolio', 'goals');
        }}
      >
        No goals yet.
      </Nothing>
    );
  }
  return (
    <ul className={styles.rows}>
      {data.goals.map((g) => (
        <GoalRow key={g.id} goal={g} />
      ))}
    </ul>
  );
}
