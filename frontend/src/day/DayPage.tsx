import { ChevronLeft, ChevronRight } from 'lucide-react';

import { useDay, useLedgerDay } from '../api/day.ts';
import { useLedgerAccounts } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { DateField } from '../components/DateField.tsx';
import { MS_PER_DAY, weekday } from '../components/dayReturns.ts';
import { localToday, WEEKDAYS } from '../components/lessonsView.ts';
import { PageBackdrop } from '../components/PageBackdrop.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { useNow } from '../components/useNow.ts';
import planner from '../planner/Planner.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import today from '../today/Today.module.css';
import styles from './Day.module.css';
import { DayBlocks } from './DayBlocks.tsx';
import { DayFolds } from './DayFolds.tsx';
import { DayMarket } from './DayMarket.tsx';
import { DayPortfolio } from './DayPortfolio.tsx';

const FIRST_DAY = '1990-01-01';
const open = (day: string) => {
  useUiStore.getState().openPage('day', day);
};

/** An arrow to the nearest day that has something; with none it stays, so the focus does. */
function Step({ to, by }: { to: string | null | undefined; by: 'Previous' | 'Next' }) {
  const Icon = by === 'Previous' ? ChevronLeft : ChevronRight;
  return (
    <Button
      variant="ghost"
      aria-label={`${by} day`}
      aria-disabled={to == null || undefined}
      title={
        to == null
          ? undefined
          : `${formatDay(to)}: the nearest day with a session, or something of yours`
      }
      onClick={() => {
        if (to != null) open(to);
      }}
    >
      <Icon size={16} aria-hidden />
    </Button>
  );
}

/**
 * A page for a day (WV6, ADR 0270): what the portfolio made and what moved it, the market, what
 * fired, what you did, the day's events and headlines, and its note. What only a later day knew is
 * apart, folded at the end. Its address holds the day (`#/day/2026-11-19`), so Back goes to the
 * one before. Information, not advice.
 */
export function DayPage({ className }: { className: string | undefined }) {
  const now = localToday(useNow(60_000));
  const day = useUiStore((s) => s.pageTabs.day) ?? now;
  const live = day === now;
  const query = useDay(day, live);
  const data = query.data;
  const accounts = useLedgerAccounts().data ?? [];
  const scope = usePortfolioScope();
  // An account deleted since is no account: all of them.
  const account = accounts.some((a) => a.id === scope.account) ? scope.account : null;
  const ledger = useLedgerDay(day, account, scope.currency, live);
  const name = `${WEEKDAYS[weekday(Date.parse(day) / MS_PER_DAY)] ?? ''} ${formatDay(day)}`;

  const actions = (
    <>
      <Step by="Previous" to={data?.previous} />
      <DateField label="Day" value={day} onChange={open} min={FIRST_DAY} max={now} />
      <Step by="Next" to={data?.next} />
    </>
  );

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Day">
      <PageHeader title="Day" actions={actions} guide="guide-chart#a-day" />
      <PageBackdrop>
        <div className={today.body}>
          <h2 className={styles.name} aria-live="polite">
            {name}
            {live && ' · so far'}
          </h2>
          <Failed error={query.error} what="The day could not be read" />
          <div className={styles.columns}>
            <div className={styles.column}>
              <DayPortfolio
                accounts={accounts}
                account={account}
                data={ledger.data}
                error={ledger.error}
              />
              {data !== undefined && <DayMarket data={data} />}
            </div>
            <div className={styles.column}>
              {data !== undefined && (
                <DayBlocks
                  data={data}
                  transactions={ledger.data?.transactions}
                  failed={ledger.isError}
                />
              )}
            </div>
          </div>
          {data === undefined && !query.isError && <Skeleton label="Reading the day…" />}
          {data !== undefined && <DayFolds key={day} data={data} />}
        </div>
      </PageBackdrop>
    </section>
  );
}
