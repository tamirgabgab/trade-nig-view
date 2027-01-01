import { useIsFetching, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';

import { useBarHistory } from '../api/bars.ts';
import { useCalendar } from '../api/calendar.ts';
import { drawingsQuery } from '../api/drawings.ts';
import { useHalts } from '../api/halts.ts';
import { useLedgerAccounts, useLedgerHoldings, useLedgerTransactions } from '../api/ledger.ts';
import { aroundToday } from '../calendar/events.ts';
import { localToday } from '../components/lessonsView.ts';
import {
  DEFAULT_EXCHANGE_ZONE,
  useChartMarks,
  type MarkGroup,
} from '../components/useChartMarks.ts';
import { PortfolioTab } from '../portfolio/PortfolioTab.tsx';
import { Theses } from '../portfolio/Theses.tsx';
import { PAGE_TABS } from '../routes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { AGAIN_MS, isAllKept, isRead, keepShell, markRead, useKeeping } from './kept.ts';

/** After the page the app opened on is there. */
const AFTER_MS = 3000;

/** The pages' own files, which an app that opens with the computer off cannot ask for. */
const pages = () =>
  Promise.all([
    import('../today/TodayPage.tsx'),
    import('../markets/MarketsPage.tsx'),
    import('../calendar/CalendarPage.tsx'),
    import('../day/DayPage.tsx'),
    import('../symbol/SymbolPage.tsx'),
    import('../status/StatusPage.tsx'),
    import('./PhoneAlerts.tsx'),
    import('./PhoneChartBar.tsx'),
    import('./PhonePanel.tsx'),
    import('./PhonePortfolio.tsx'),
  ]);

/**
 * With the computer on, what is worth having without it is read before it is asked for (PH4; the
 * user's choice): the portfolio's history in all its tabs, the transactions, the calendar around
 * today and the daily bars of what is held. The rest is kept as it is opened.
 */
export function ReadAhead() {
  const on = useKeeping((s) => s.on);
  const client = useQueryClient();
  const [reading, setReading] = useState(false);
  useEffect(() => {
    if (!on) return;
    let tried = -Infinity;
    const begin = () => {
      // One that could not be kept whole is tried again at the next opening, not each time the app
      // is come back to.
      if (document.visibilityState !== 'visible' || Date.now() - tried < AGAIN_MS || isRead())
        return;
      tried = Date.now();
      setReading(true);
    };
    const first = setTimeout(begin, AFTER_MS);
    document.addEventListener('visibilitychange', begin);
    return () => {
      clearTimeout(first);
      document.removeEventListener('visibilitychange', begin);
    };
  }, [on]);
  const done = useCallback(
    (shell: boolean) => {
      if (shell && isAllKept(client)) markRead();
      setReading(false);
    },
    [client],
  );
  return on && reading ? <Reading onDone={done} /> : null;
}

const TABS = PAGE_TABS.portfolio.map(([id]) => id);

/** One page's part at a time, drawn outside the page: each asks for exactly what it will ask for
 *  when it is opened, whatever that is. */
function Reading({ onDone }: { onDone: (shell: boolean) => void }) {
  const list = useLedgerAccounts().data;
  const holdings = useLedgerHoldings().data?.holdings;
  useLedgerTransactions();
  useCalendar({ ...aroundToday(localToday()), symbols: null });
  const account = usePortfolioScope((s) => s.account);
  const [box] = useState(() => document.createElement('div'));
  const [at, setAt] = useState(0);
  const quiet = useIsFetching({ predicate: (q) => q.queryKey[0] !== 'health' }) === 0;
  const known = list !== undefined && holdings !== undefined;
  const held = [...new Set(holdings?.flatMap((h) => (h.has_bars ? [h.chart_symbol] : [])))];
  const tab = TABS[at];
  const symbol = held[at - TABS.length];
  const over = known && (list.length === 0 || (tab === undefined && symbol === undefined));
  // Whether the page and its files are kept; null: not yet.
  const [shell, setShell] = useState<boolean | null>(null);
  useEffect(() => {
    pages()
      .then(keepShell)
      .then(
        () => {
          setShell(true);
        },
        () => {
          setShell(false);
        },
      );
  }, []);
  useEffect(() => {
    if (!known || !quiet || (over && shell === null)) return;
    // An answer can ask for another.
    const next = over ? setTimeout(onDone, 200, shell) : setTimeout(setAt, 200, at + 1);
    return () => {
      clearTimeout(next);
    };
  }, [known, over, at, quiet, shell, onDone]);
  if (!known || over) return null;
  return createPortal(
    symbol !== undefined ? (
      <HeldChart key={symbol} symbol={symbol} />
    ) : tab === undefined ? null : tab === 'holdings' ? (
      <Theses /> // the rest of it is read above
    ) : (
      <PortfolioTab tab={tab} account={account} accounts={list} />
    ),
    box,
  );
}

const NONE_HIDDEN: ReadonlySet<MarkGroup> = new Set();

/** What the daily chart of a holding asks for: its bars, your trades on them, your drawings. */
function HeldChart({ symbol }: { symbol: string }) {
  const adjusted = useChartStore((s) => s.adjusted);
  const interval = '1D';
  const { bars } = useBarHistory({ symbol, interval, adjusted, transform: 'none' });
  useQuery(drawingsQuery(symbol));
  useHalts();
  useChartMarks({
    symbol,
    interval,
    bars,
    adjusted,
    zone: DEFAULT_EXCHANGE_ZONE,
    hidden: NONE_HIDDEN,
    enabled: true,
  });
  return null;
}
