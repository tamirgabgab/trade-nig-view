import { ChevronRight, Sunrise } from 'lucide-react';
import { Fragment, type ReactNode } from 'react';

import {
  useLedgerAdvanceDue,
  useLedgerOverview,
  useLedgerReviews,
  type LedgerOverview,
} from '../api/ledger.ts';
import { useSymbols } from '../api/market.ts';
import { POLL_MS, useToday, type Today } from '../api/today.ts';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { EmptyState } from '../components/EmptyState.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { amountsIn, format, plural } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { goToLink } from '../components/goToLink.ts';
import { PageBackdrop } from '../components/PageBackdrop.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { Sparkline } from '../components/Sparkline.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useNow } from '../components/useNow.ts';
import planner from '../planner/Planner.module.css';
import { dayPercent, halfText } from '../portfolio/ledgerView.ts';
import { useYearEnd } from '../portfolio/useYearEnd.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore, type SidebarTab, type View } from '../store/uiStore.ts';
import styles from './Today.module.css';

const ui = useUiStore.getState;

function chart(symbol: string): void {
  useChartStore.getState().setSymbol(symbol);
  ui().setView('chart');
}

const SIGN: Record<string, string> = { USD: '$', ILS: '₪' };
const money = (value: number | null, currency: string, signed = true) =>
  format(value, 'money', { signed, currency: SIGN[currency] ?? currency });
const pct = (value: number | null) => format(value, 'percent', { signed: true });

/** A trend portfolio's fill is a part bought or sold, not a trade opened or closed. */
const fillName = ({ part, action }: Today['accounts'][number]['fills'][number]) =>
  action === 'entry' ? (part ? 'Buy' : 'Entry') : part ? 'Sell' : 'Exit';

interface BlockProps {
  title: string;
  count: number;
  open: [label: string, go: () => void];
  /** Shown first, and the block with it, with nothing new too. */
  lead?: ReactNode;
  rows: ReactNode;
}

/** One block with something new: its title and count, its rows, and the page that holds the rest. */
function Block({ title, count, open, lead, rows }: BlockProps) {
  return (
    <Card
      title={count === 0 ? title : `${title} · ${format(count, 'count')}`}
      className={styles.block}
      actions={
        <Button variant="ghost" size="sm" onClick={open[1]}>
          {open[0]}
        </Button>
      }
    >
      <ul className={styles.rows}>
        {lead}
        {rows}
      </ul>
    </Card>
  );
}

/** A row that goes where its item lives; `symbol`: its right-click opens that symbol's menu. */
function Row({
  go,
  title,
  symbol,
  children,
}: {
  go: () => void;
  title: string;
  symbol?: string;
  children: ReactNode;
}) {
  return (
    <li>
      <button
        type="button"
        className={styles.row}
        data-symbol-menu={symbol}
        title={title}
        onClick={go}
      >
        {children}
      </button>
    </li>
  );
}

const page = (view: View) => () => {
  ui().setView(view);
};

/** A side panel tab lives on the chart: the chart first, then the tab. */
const side = (tab: SidebarTab) => () => {
  ui().setView('chart');
  ui().openSidebar(tab);
};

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

/** The portfolio's last session in one line (QW5): its change, as the page's headline has it, and
 *  the holding that moved it most, by shekels. Null: nothing held had a session. */
function sessionLine({ total, holdings }: LedgerOverview): ReactNode {
  if (total.closes_to === null) return null;
  const moved = new Map<string, { amount: number; base: number }>();
  for (const { symbol, day, weight_pct } of holdings) {
    if (day === null || weight_pct === null) continue; // a Model's is in no total
    const { amount = 0, base = 0 } = moved.get(symbol) ?? {};
    moved.set(symbol, { amount: amount + day.amount, base: base + day.base });
  }
  const [most] = [...moved].sort(([, a], [, b]) => Math.abs(b.amount) - Math.abs(a.amount));
  const change = (d: { amount: number; base: number }) => (
    <Gain value={d.amount} text={`${money(d.amount, 'ILS')} (${pct(dayPercent(d))})`} />
  );
  return (
    <Row
      title="Open the portfolio"
      go={() => {
        ui().openPage('portfolio', 'holdings');
      }}
    >
      <span className={styles.session}>
        {formatDay(total.closes_to)}: {change(total.day)}
        {most !== undefined && most[1].amount !== 0 && (
          <>
            , {most[0]} moved it most: {change(most[1])}
          </>
        )}
      </span>
    </Row>
  );
}

function Blocks({ day, session }: { day: Today; session: ReactNode }) {
  const { portfolio } = day;
  const symbols = useSymbols().data;
  const blocks: BlockProps[] = [
    {
      title: 'What fired',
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

    {
      title: 'Paper accounts',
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
                <EventTime time={f.time} />
              </Row>
            ))}
          </ul>
        </li>
      )),
    },

    {
      title: 'Journal',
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

    {
      title: 'Calendar',
      count: day.calendar.length,
      open: ['Open calendar', page('calendar')],
      rows: day.calendar.map((e) => (
        <Row
          key={`${e.date}-${e.kind}-${e.symbol ?? ''}-${e.title}`}
          title={
            e.symbol === null ? 'Open this day in the calendar' : `Open ${symbolName(e.symbol)}`
          }
          go={() => {
            if (e.symbol === null) ui().openRow({ place: 'calendar', id: e.date.slice(0, 7) });
            else chart(e.symbol);
          }}
        >
          <span className={styles.main}>{e.title}</span>
          <span className={styles.muted}>{formatDay(e.date)}</span>
        </Row>
      )),
    },

    {
      title: 'Proposals',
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

    {
      title: 'Data problems',
      count: day.problems.length,
      open: ['Open data quality', side('quality')],
      rows: day.problems.map((p, i) => (
        <Row
          key={`${p.kind}-${p.symbol ?? ''}-${String(i)}`}
          title={p.kind === 'backup' ? 'Open Settings › Storage' : 'Open the data quality panel'}
          go={() => {
            if (p.kind === 'backup') {
              ui().openSettingsSection('storage');
              return;
            }
            if (p.symbol !== null) useChartStore.getState().setSymbol(p.symbol);
            side('quality')();
          }}
        >
          <span className={styles.main}>
            {datesIn(p.symbol === null ? p.text : `${symbolName(p.symbol)}: ${p.text}`)}
          </span>
          {p.created !== null && <EventTime time={p.created} />}
        </Row>
      )),
    },

    {
      title: 'Movers',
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
              chart(m.symbol);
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

    {
      title: 'Portfolio',
      count: portfolio.added.length + portfolio.imported.length + portfolio.holdings.length,
      open: ['Open portfolio', page('portfolio')],
      lead: session,
      rows: (
        <>
          {portfolio.added.map((t) => (
            <TransactionRow key={`t${String(t.id)}`} t={t} />
          ))}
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
              <Gain value={h.value_change} text={money(h.value_change, h.currency)} />
              <span className={styles.change}>
                <Gain value={h.change_pct} text={pct(h.change_pct)} />
              </span>
            </Row>
          ))}
        </>
      ),
    },
  ];
  const shows = (b: BlockProps) => b.count > 0 || b.lead != null;
  const quiet = blocks.filter((b) => !shows(b));
  return (
    <>
      <div className={styles.grid}>
        {blocks.filter(shows).map((b) => (
          <Block key={b.title} {...b} />
        ))}
      </div>
      {quiet.length > 0 && (
        <p className={styles.quiet}>
          Nothing new in:{' '}
          {quiet.map((b, k) => (
            <Fragment key={b.title}>
              {k > 0 && ', '}
              <button type="button" className={styles.link} title={b.open[0]} onClick={b.open[1]}>
                {b.title}
              </button>
            </Fragment>
          ))}
        </p>
      )}
    </>
  );
}

/** In December, one line when a sale by its end would lower the year's tax (RM2): how many
 *  holdings and how many days, no amount. */
function YearEnd() {
  const december = useNow(60_000).getMonth() === 11;
  const data = useYearEnd(undefined, december).data;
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

const empty = (d: Today) =>
  d.fired.length +
    d.accounts.length +
    d.journal.length +
    d.calendar.length +
    d.proposals.length +
    d.problems.length +
    d.movers.length +
    d.portfolio.added.length +
    d.portfolio.imported.length +
    d.portfolio.holdings.length ===
  0;

/**
 * Today (UT5, ADR 0192): what changed in the user's own things since the last look, in one page
 * of blocks that each open where the item lives. The boundary moves only on Mark all as seen
 * (Settings' `general.todaySeen`, synced); with none yet, a day back. Information, not advice.
 */
export function TodayPage({ className }: { className: string | undefined }) {
  const general = useSettingsStore((s) => s.general);
  const setSettings = useSettingsStore((s) => s.set);
  const query = useToday(general.todaySeen);
  const day = query.data;
  const overview = useLedgerOverview(POLL_MS);
  const session = overview.data === undefined ? null : sessionLine(overview.data);

  const actions = (
    <>
      {day !== undefined && (
        <span className={styles.since}>
          Since <EventTime time={day.since} />
        </span>
      )}
      <Button
        disabled={day === undefined}
        title="Move the boundary to now: the next look shows only what changes after it"
        onClick={() => {
          if (day !== undefined) setSettings({ general: { ...general, todaySeen: day.now } });
        }}
      >
        Mark all as seen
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
          {query.isError && <p role="alert">Today could not be read. It retries every minute.</p>}
          {day === undefined && !query.isError && <Skeleton label="Reading what changed…" />}
          {day !== undefined &&
            (empty(day) && session === null ? (
              <EmptyState icon={<Sunrise size={32} />}>
                Nothing changed in your alerts, accounts, journal, calendar, data or portfolio since
                the last look.
              </EmptyState>
            ) : (
              <Blocks day={day} session={session} />
            ))}
        </div>
      </PageBackdrop>
    </section>
  );
}
