import { useCallback, useState } from 'react';

import {
  useLedgerGoals,
  useLedgerMonth,
  type LedgerAccount,
  type LedgerTransaction,
} from '../api/ledger.ts';
import { errorText } from '../api/client.ts';
import { Button } from '../components/Button.tsx';
import panel from '../components/IndicatorSettingsPanel.module.css';
import { localToday, monthName } from '../components/lessonsView.ts';
import { ModalShell } from '../components/ModalShell.tsx';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { REPORT_PART_IDS, REPORT_PARTS, type ReportPart } from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { ApartmentSelect } from './ApartmentSelect.tsx';
import { Failed } from './Failed.tsx';
import { DEFAULT_BENCHMARK } from './ledgerView.ts';
import { MonthReport } from './MonthReport.tsx';
import { monthsOf } from './reportRows.ts';
import styles from './Portfolio.module.css';
import { useEmployer, useEmployerKey } from './useEmployer.ts';
import { HOME_TAB, NO_APARTMENT, useNetWorth } from './useNetWorth.ts';

/** What the paper says of the apartment in the net worth. */
function apartmentText({ choice, bare, error }: ReturnType<typeof useNetWorth>): string[] {
  if (choice === NO_APARTMENT) return [];
  const name =
    choice === HOME_TAB ? 'the Planner’s Apartment tab' : `the Planner’s scenario “${choice}”`;
  if (error !== null)
    return [`Without the apartment of ${name}, which could not be computed: ${errorText(error)}.`];
  return bare ? [] : [`With the apartment of ${name}.`];
}

/** Kept numbers of before the ledger's last change, or whose new read failed, are not printed (DH9). */
const stale = (q: { isFetching: boolean; isError: boolean }) => q.isFetching || q.isError;

/** The parts that are of every account together. */
const WHOLE: readonly ReportPart[] = ['worth', 'goals'];

/**
 * The monthly report (DH8, ADR 0298): a month and its parts, printed or saved as PDF through the
 * browser's own dialog. The ticks are kept for the next time. Of `account`, or (null) every real
 * one; the net worth and the goals are of all of them only.
 */
export function MonthDialog({
  account,
  accounts,
  transactions,
  onClose,
}: {
  account: LedgerAccount | null;
  accounts: readonly LedgerAccount[];
  transactions: readonly LedgerTransaction[];
  onClose: () => void;
}) {
  const months = monthsOf(transactions, accounts, account?.id ?? null, localToday());
  // The last full month, when there was one.
  const [month, setMonth] = useState(months[1] ?? months[0] ?? localToday().slice(0, 7));
  const [printing, setPrinting] = useState(false);
  const portfolio = useSettingsStore((s) => s.portfolio);
  const currency = usePortfolioScope((s) => s.currency);
  const report = useLedgerMonth(month, account?.id ?? null, currency, DEFAULT_BENCHMARK);
  const net = useNetWorth();
  const employer = useEmployer();
  const goals = useLedgerGoals([
    ...useEmployerKey(),
    portfolio.goal_odds_pct,
    portfolio.goal_real_pct,
  ]);
  const can = (part: ReportPart) => account === null || !WHOLE.includes(part);
  const parts = portfolio.report_parts.filter(can);
  const { data } = report;
  const failed =
    report.error ??
    (parts.includes('worth') ? net.error : null) ??
    (parts.includes('goals') ? goals.error : null);
  const ready =
    data !== undefined &&
    !stale(report) &&
    (!parts.includes('worth') || (net.worth !== undefined && !net.stale && !employer.isFetching)) &&
    (!parts.includes('goals') || (goals.data !== undefined && !stale(goals)));
  const printed = useCallback(() => {
    setPrinting(false);
  }, [setPrinting]);
  return (
    <ModalShell title="Monthly report" onClose={onClose} guide="guide-portfolio#the-monthly-report">
      <div className={styles.monthly}>
        <p className={styles.note}>
          {account === null ? 'Every real account' : account.name}, in {currency}, on up to three A4
          pages: print it, or save it as a PDF, in the browser’s own window. It holds your amounts.
        </p>
        <label className={styles.field}>
          Month
          <select
            value={month}
            onChange={(e) => {
              setMonth(e.target.value);
            }}
          >
            {months.map((m, i) => (
              <option key={m} value={m}>
                {monthName(m)}
                {i === 0 ? ' (until today)' : ''}
              </option>
            ))}
          </select>
        </label>
        <fieldset className={styles.parts}>
          <legend>What is in it</legend>
          {REPORT_PART_IDS.map((part) => (
            <label key={part} className={panel.check}>
              <input
                type="checkbox"
                checked={parts.includes(part)}
                disabled={!can(part)}
                onChange={(e) => {
                  useSettingsStore.getState().set({
                    portfolio: {
                      ...portfolio,
                      report_parts: REPORT_PART_IDS.filter((p) =>
                        p === part ? e.target.checked : portfolio.report_parts.includes(p),
                      ),
                    },
                  });
                }}
              />
              {REPORT_PARTS[part]}
              {!can(part) && ' (of all accounts only)'}
            </label>
          ))}
        </fieldset>
        {parts.includes('worth') && net.scenarios.length > 0 && (
          <ApartmentSelect choice={net.choice} onChange={net.setChoice} scenarios={net.scenarios} />
        )}
        <Failed error={failed} />
        <div className={styles.bar}>
          <Button
            variant="primary"
            // Never while it prints: disabled, it would lose the focus Esc and Tab need after it.
            disabled={(!ready && !printing) || parts.length === 0}
            onClick={() => {
              setPrinting(true);
            }}
          >
            {ready || printing || failed !== null ? 'Print' : 'Reading the month…'}
          </Button>
        </div>
      </div>
      {printing && data !== undefined && (
        <MonthReport
          month={month}
          data={data}
          parts={parts}
          account={account}
          accounts={accounts}
          currency={currency}
          worth={net.worth}
          notes={[
            ...apartmentText(net),
            ...(employer.isError || (employer.data?.awards.length ?? 0) > 0
              ? ['Without the employer’s vested shares: the days you sold some are not recorded.']
              : []),
          ]}
          goals={goals.data}
          onDone={printed}
        />
      )}
    </ModalShell>
  );
}
