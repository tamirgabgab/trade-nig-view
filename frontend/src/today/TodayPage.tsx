import { ChevronRight, Sunrise } from 'lucide-react';
import { Fragment, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

import { useLedgerAdvanceDue, useLedgerReviews } from '../api/ledger.ts';
import { useSymbols } from '../api/market.ts';
import { useToday, type Today } from '../api/today.ts';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { EmptyState } from '../components/EmptyState.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { FillTime } from '../components/FillTime.tsx';
import { amountsIn, format, plural } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { goToLink } from '../components/goToLink.ts';
import { openSide } from '../components/openSide.ts';
import { PageBackdrop } from '../components/PageBackdrop.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { Sparkline } from '../components/Sparkline.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useNow } from '../components/useNow.ts';
import planner from '../planner/Planner.module.css';
import { halfText } from '../portfolio/ledgerView.ts';
import { useBankChecksLeft } from '../portfolio/bankList.ts';
import { useYearEnd } from '../portfolio/useYearEnd.ts';
import { onPhone } from '../store/onPhone.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore, type SidebarTab, type View } from '../store/uiStore.ts';
import type { TodayCard } from '../store/generalSettings.ts';
import { CARD_TITLES, phoneCards, useTodayLayout } from './cards.ts';
import { CustomizeDialog } from './CustomizeDialog.tsx';
import { fillName } from './fillName.ts';
import { ComingUp, EventRows, GoalsNow, PortfolioNow } from './HomeCards.tsx';
import { notIn } from './upcoming.ts';
import { showOnChart } from '../components/showOnChart.ts';
import { Row } from './Row.tsx';
import styles from './Today.module.css';

const ui = useUiStore.getState;

const SIGN: Record<string, string> = { USD: '$', ILS: '₪' };
const money = (value: number | null, currency: string, signed = true) =>
  format(value, 'money', { signed, currency: SIGN[currency] ?? currency });
const pct = (value: number | null) => format(value, 'percent', { signed: true });

interface BlockProps {
  count: number;
  open: [label: string, go: () => void];
  /** What is, first in the card, which then shows with nothing new too (DH6). */
  now?: ReactNode;
  rows?: ReactNode;
}

/** One card: its title and count, what is and what is new, and the page that holds the rest. */
function Block({
  title,
  count,
  open,
  now,
  rows,
  tall,
}: BlockProps & { title: string; tall: boolean }) {
  return (
    <Card
      title={count === 0 ? title : `${title} · ${format(count, 'count')}`}
      className={`${styles.block} ${tall ? styles.tall : ''}`}
      actions={
        <Button variant="ghost" size="sm" onClick={open[1]}>
          {open[0]}
        </Button>
      }
    >
      {now}
      {count > 0 && rows !== undefined && <ul className={styles.rows}>{rows}</ul>}
    </Card>
  );
}

const page = (view: View) => () => {
  ui().setView(view);
};

const side = (tab: SidebarTab) => () => {
  openSide(tab);
};

type Problem = Today['problems'][number];
const problemText = (p: Problem) =>
  datesIn(p.symbol === null ? p.text : `${symbolName(p.symbol)}: ${p.text}`);
function openProblem(p: Problem): void {
  if (p.kind === 'backup') {
    ui().openSettingsSection('storage');
    return;
  }
  if (p.symbol === null) side('quality')();
  else showOnChart(p.symbol, { tab: 'quality' });
}

/** The transactions typed one by one that the card lists; the older ones are behind a line (DP1). */
const TYPED_SHOWN = 5;

/** A transaction the ledger got since. */
function TransactionRow({ t }: { t: Today['portfolio']['added'][number] }) {
  return (
    <Row title="Open the portfolio" go={page('portfolio')}>
      <span className={styles.main}>
        Added {t.kind.replace('_', ' ')} {t.symbol ?? ''}
      </span>
      <span>{money(t.amount, t.currency, false)}</span>
      <span className={styles.muted}>{formatDay(t.day)}</span>
    </Row>
  );
}

function Blocks({ day, order }: { day: Today; order: readonly TodayCard[] }) {
  const { portfolio, upcoming } = day;
  const calendar = order.includes('upcoming') ? notIn(day.calendar, upcoming.events) : day.calendar;
  const symbols = useSymbols().data;
  const blocks: Record<TodayCard, BlockProps> = {
    upcoming: {
      count: upcoming.events.length,
      open: ['Open the calendar page', page('calendar')],
      now: <ComingUp of={upcoming} />,
    },

    goals: {
      count: 0,
      open: [
        'Open goals',
        () => {
          ui().openPage('portfolio', 'goals');
        },
      ],
      now: <GoalsNow />,
    },

    fired: {
      count: day.fired.length,
      open: ['Open alerts', side('alerts')],
      rows: day.fired.map((m) => (
        <Row
          key={m.id}
          title={amountsIn(m.body || m.title)}
          go={() => {
            if (m.link) goToLink(m.link);
          }}
        >
          <span className={styles.main}>{amountsIn(m.title)}</span>
          <EventTime time={m.created} />
        </Row>
      )),
    },

    accounts: {
      count: day.accounts.length,
      open: [
        'Open accounts',
        () => {
          ui().openPage('agents', 'accounts');
        },
      ],
      rows: day.accounts.map((a) => (
        <li key={a.id} className={styles.group}>
          <div className={styles.head}>
            <span className={styles.main}>{a.name}</span>
            <span className={styles.muted}>{a.status}</span>
            <span>{format(a.equity, 'money', { currency: '₪' })}</span>
            <span className={styles.change}>
              <Gain value={a.change_pct} text={pct(a.change_pct)} />
            </span>
          </div>
          <ul className={styles.rows}>
            {a.fills.map((f) => (
              <Row
                key={f.seq}
                title={`Open ${a.name} at this fill`}
                go={() => {
                  ui().openRow({ place: 'account', id: a.id, row: f.seq });
                }}
              >
                <span className={styles.main}>
                  {fillName(f)} {symbolName(f.symbol ?? '')}
                </span>
                <span>{format(f.price, 'price')}</span>
                <FillTime time={f.time} interval={f.interval} />
              </Row>
            ))}
          </ul>
        </li>
      )),
    },

    journal: {
      count: day.journal.length,
      open: ['Open the journal', side('tradeplan')],
      rows: day.journal.map((d) => (
        <Row
          key={d.id}
          title="Open this decision in the Trade plan"
          go={() => {
            ui().openRow({ place: 'journal', id: d.id });
          }}
        >
          <span className={styles.main}>
            {symbolName(d.symbol)} {d.side}
          </span>
          <span className={styles.muted}>{d.code.replace('_', ' ')}</span>
          <span className={styles.change}>
            <Gain
              value={d.r}
              text={d.r === null ? '—' : `${format(d.r, 'number', { signed: true })}R`}
            />
          </span>
        </Row>
      )),
    },

    calendar: {
      count: calendar.length,
      open: ['Open calendar', page('calendar')],
      rows: <EventRows events={calendar} />,
    },

    proposals: {
      count: day.proposals.length,
      open: [
        'Open proposals',
        () => {
          ui().openPage('agents', 'research');
        },
      ],
      rows: day.proposals.map((p) => (
        <Row
          key={p.id}
          title="Open the agent's proposals"
          go={() => {
            ui().openPage('agents', 'research');
          }}
        >
          <span className={styles.main}>{p.title}</span>
          {p.new && <span className={styles.tag}>New</span>}
        </Row>
      )),
    },

    problems: {
      count: day.problems.length,
      open: ['Open data quality', side('quality')],
      rows: day.problems.map((p, i) => (
        <Row
          key={`${p.kind}-${p.symbol ?? ''}-${String(i)}`}
          title={p.kind === 'backup' ? 'Open Settings › Storage' : 'Open the data quality panel'}
          go={() => {
            openProblem(p);
          }}
        >
          <span className={styles.main}>{problemText(p)}</span>
          {p.created !== null && <EventTime time={p.created} />}
        </Row>
      )),
    },

    movers: {
      count: day.movers.length,
      open: ['Open the chart', page('chart')],
      rows: day.movers.map((m) => {
        const company = symbols?.find((s) => s.symbol === m.symbol)?.name;
        return (
          <Row
            key={m.symbol}
            title={`Open ${symbolName(m.symbol)} on the chart`}
            symbol={m.symbol}
            go={() => {
              showOnChart(m.symbol);
            }}
          >
            <span>{symbolName(m.symbol)}</span>
            <span className={`${styles.main} ${styles.muted}`}>{company}</span>
            <Sparkline values={m.spark} />
            <span className={styles.change}>{format(m.last, 'price')}</span>
            <span className={styles.change}>
              <Gain value={m.change_pct} text={pct(m.change_pct)} />
            </span>
          </Row>
        );
      }),
    },

    portfolio: {
      count: portfolio.added.length + portfolio.imported.length + portfolio.holdings.length,
      open: ['Open portfolio', page('portfolio')],
      now: <PortfolioNow />,
      rows: (
        <>
          {portfolio.added.slice(0, TYPED_SHOWN).map((t) => (
            <TransactionRow key={`t${String(t.id)}`} t={t} />
          ))}
          {portfolio.added.length > TYPED_SHOWN && (
            <li>
              <details className={styles.imported}>
                <summary className={styles.row}>
                  <ChevronRight size={14} aria-hidden />
                  <span className={styles.main}>
                    {plural(portfolio.added.length - TYPED_SHOWN, 'more transaction')}
                  </span>
                </summary>
                <ul className={styles.rows}>
                  {portfolio.added.slice(TYPED_SHOWN).map((t) => (
                    <TransactionRow key={t.id} t={t} />
                  ))}
                </ul>
              </details>
            </li>
          )}
          {portfolio.imported.map((i) => (
            <li key={`i${String(i.id)}`}>
              <details className={styles.imported}>
                <summary className={styles.row}>
                  <ChevronRight size={14} aria-hidden />
                  <span className={styles.main}>Imported {plural(i.rows, 'transaction')}</span>
                  <span className={styles.muted} dir="auto">
                    {i.file_name}, {i.account}
                  </span>
                </summary>
                <ul className={styles.rows}>
                  {i.transactions.map((t) => (
                    <TransactionRow key={t.id} t={t} />
                  ))}
                </ul>
                {i.rows > i.transactions.length && (
                  <p className={styles.more}>
                    The newest {format(i.transactions.length, 'count')}; the portfolio has them all.
                  </p>
                )}
              </details>
            </li>
          ))}
          {portfolio.holdings.map((h) => (
            <Row
              key={`h${String(h.account_id)}-${h.symbol}`}
              title="Open the portfolio"
              symbol={h.chart_symbol}
              go={page('portfolio')}
            >
              <span className={styles.main}>{h.symbol}</span>
              {h.value_change === null ? (
                <span className={styles.muted}>Too few bars for a day’s move</span>
              ) : (
                <>
                  <Gain value={h.value_change} text={money(h.value_change, h.currency)} />
                  <span className={styles.change}>
                    <Gain value={h.change_pct} text={pct(h.change_pct)} />
                  </span>
                </>
              )}
            </Row>
          ))}
        </>
      ),
    },
  };
  const shows = (id: TodayCard) => blocks[id].count > 0 || blocks[id].now !== undefined;
  const quiet = order.filter((id) => !shows(id));
  return (
    <>
      <div className={styles.grid}>
        {order.filter(shows).map((id) => (
          <Block key={id} title={CARD_TITLES[id]} tall={id === 'portfolio'} {...blocks[id]} />
        ))}
      </div>
      {quiet.length > 0 && (
        <p className={styles.quiet}>
          Nothing new in:{' '}
          {quiet.map((id, k) => (
            <Fragment key={id}>
              {k > 0 && ', '}
              <button
                type="button"
                className={styles.link}
                title={blocks[id].open[0]}
                onClick={blocks[id].open[1]}
              >
                {CARD_TITLES[id]}
              </button>
            </Fragment>
          ))}
        </p>
      )}
    </>
  );
}

/** With the Data problems card hidden, one line still says there are any (DH6). */
function ProblemsLine({ problems }: { problems: Today['problems'] }) {
  const [first] = problems;
  if (first === undefined) return null;
  return (
    <button
      type="button"
      className={`${styles.row} ${styles.yearEnd} ${styles.urgent}`}
      onClick={() => {
        openProblem(first);
      }}
    >
      {plural(problems.length, 'data problem')}: {problemText(first)}
    </button>
  );
}

/** In December, one line when a sale by its end would lower the year's tax (RM2): how many
 *  holdings and how many days, no amount. */
function YearEnd() {
  const december = useNow(60_000).getMonth() === 11;
  const data = useYearEnd(undefined, december).data;
  const checks = useBankChecksLeft(data?.year);
  if (!december || data === undefined || data.lines.length === 0) return null;
  return (
    <button
      type="button"
      className={`${styles.row} ${styles.yearEnd}`}
      onClick={() => {
        ui().openPage('portfolio', 'income');
      }}
    >
      {plural(data.lines.length, 'holding')} at a loss would lower this year&apos;s tax if sold by
      31 December: {data.days_left === 0 ? 'the last day' : `${plural(data.days_left, 'day')} left`}
      {checks > 0 && `, ${plural(checks, 'check')} left with your bank`}
    </button>
  );
}

/** The half-year tax report that is near, or late, and not marked as reported (RM3): the sales it
 *  is for and its day, no amount. A warning in its last week. */
function AdvanceDue() {
  const ahead = useSettingsStore((s) => s.portfolio.advance_remind_days);
  const today = useNow(60_000).toDateString();
  const due = useLedgerAdvanceDue([ahead, today]).data;
  if (due == null) return null;
  const left =
    due.days_left < 0
      ? `${plural(-due.days_left, 'day')} late, or mark it as reported`
      : due.days_left === 0
        ? 'today'
        : `${plural(due.days_left, 'day')} left`;
  return (
    <button
      type="button"
      className={`${styles.row} ${styles.yearEnd} ${due.urgent ? styles.urgent : ''}`}
      onClick={() => {
        ui().openPage('portfolio', 'income');
      }}
    >
      If you file a yearly tax return: report {halfText(due.half)} {due.year}&apos;s{' '}
      {plural(due.sales, 'sale')} with no Israeli tax withheld by {formatDay(due.report_by)}: {left}
    </button>
  );
}

/** The held symbols whose thesis is due a look (RM9), by name: this page shows them anyway. */
function ThesesDue() {
  const due = useLedgerReviews(useNow(60_000).toDateString()).data ?? [];
  if (due.length === 0) return null;
  return (
    <button
      type="button"
      className={`${styles.row} ${styles.yearEnd}`}
      onClick={() => {
        ui().openPage('portfolio', 'holdings');
      }}
    >
      Does what you wrote when you bought them still hold? {due.map((d) => d.symbol).join(', ')}
    </button>
  );
}

/**
 * Today (UT5, ADR 0192): what is (the portfolio, what is ahead, the goals) and what changed in the
 * user's own things since the last look, in cards that each open where the item lives and that
 * Customize hides and orders (DH6, ADR 0296). The boundary moves only on Mark all as seen
 * (Settings' `general.todaySeen`, synced); with none yet, a day back. Information, not advice.
 */
export function TodayPage({ className }: { className: string | undefined }) {
  const general = useSettingsStore((s) => s.general);
  const setSettings = useSettingsStore((s) => s.set);
  const query = useToday(general.todaySeen);
  const day = query.data;
  const [{ order, hidden }] = useTodayLayout();
  const [customize, setCustomize] = useState(false);
  const shown = (onPhone() ? phoneCards(order) : order).filter((card) => !hidden.includes(card));
  const openCustomize = () => {
    setCustomize(true);
  };

  const actions = (
    <>
      {day !== undefined && (
        <span className={styles.since}>
          Since <EventTime time={day.since} />
        </span>
      )}
      {day !== undefined && (
        <Button
          title="Open the page of the last New York session that closed"
          onClick={() => {
            ui().openPage('day', day.session);
          }}
        >
          Last session: {formatDay(day.session)}
        </Button>
      )}
      <Button
        data-edits=""
        disabled={day === undefined}
        title="Move the boundary to now: the next look shows only what changes after it"
        onClick={() => {
          if (day !== undefined) setSettings({ general: { ...general, todaySeen: day.now } });
        }}
      >
        Mark all as seen
      </Button>
      <Button data-edits="" title="Choose the cards and their order" onClick={openCustomize}>
        Customize
      </Button>
    </>
  );

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Today">
      <PageHeader title="Today" actions={actions} guide="guide-chart#today" />
      <PageBackdrop>
        <div className={styles.body}>
          <AdvanceDue />
          <ThesesDue />
          <YearEnd />
          {day !== undefined && hidden.includes('problems') && !onPhone() && (
            <ProblemsLine problems={day.problems} />
          )}
          {query.isError && <p role="alert">Today could not be read. It retries every minute.</p>}
          {day === undefined && !query.isError && <Skeleton label="Reading what changed…" />}
          {day !== undefined &&
            (shown.length === 0 ? (
              <EmptyState
                icon={<Sunrise size={32} />}
                action={{ label: 'Choose the cards', onClick: openCustomize }}
              >
                Every card is hidden.
              </EmptyState>
            ) : (
              <Blocks day={day} order={shown} />
            ))}
        </div>
      </PageBackdrop>
      {customize &&
        createPortal(
          <CustomizeDialog
            onClose={() => {
              setCustomize(false);
            }}
          />,
          document.body,
        )}
    </section>
  );
}
