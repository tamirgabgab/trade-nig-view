import { useJournal } from '../api/journal.ts';
import { useLedgerAccounts, useLedgerTransactions } from '../api/ledger.ts';
import type { SymbolInfo } from '../api/market.ts';
import type { SymbolPageQuery } from '../api/symbolPage.ts';
import { Badge } from '../components/Badge.tsx';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { localDate } from '../components/formatClock.ts';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { OUTCOMES } from '../components/journalView.ts';
import { localToday } from '../components/lessonsView.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import day from '../day/Day.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { KIND_LABELS, money, unitsText } from '../portfolio/ledgerView.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Row } from '../today/Row.tsx';
import today from '../today/Today.module.css';
import { FirstRows } from './FirstRows.tsx';

/** The transactions and the decisions of the journal in one list, the newest first: a transaction
 *  opens the page of its day, a decision the journal. */
export function SymbolDid({ info, page }: { info: SymbolInfo; page: SymbolPageQuery }) {
  const transactions = useLedgerTransactions();
  const accounts = useLedgerAccounts().data;
  const journal = useJournal();
  const ui = useUiStore.getState;
  const now = localToday();
  const rows = [
    ...(transactions.data ?? [])
      .filter((t) => page.data?.names.includes(t.symbol ?? ''))
      .map((t) => {
        const account = accounts?.find((a) => a.id === t.account_id);
        // One typed ahead has no page yet.
        const ahead = t.day > now;
        return {
          on: t.day,
          row: (
            <Row
              key={`t${String(t.id)}`}
              title={
                ahead ? "Open the portfolio's holdings" : `Open the page of ${formatDay(t.day)}`
              }
              go={() => {
                if (ahead) ui().openPage('portfolio', 'holdings');
                else ui().openPage('day', t.day);
              }}
            >
              <span>{formatDay(t.day)}</span>
              <span className={today.main}>
                {KIND_LABELS[t.kind]}
                {account !== undefined && `, ${account.name}`}{' '}
                {account?.kind === 'model' && <Badge>Model</Badge>}
              </span>
              {t.ratio !== null && <span>×{format(t.ratio, 'ratio')}</span>}
              {t.units !== null && <span className={today.muted}>{unitsText(t.units)} units</span>}
              {t.amount !== null && <span>{money(t.amount, t.currency)}</span>}
            </Row>
          ),
        };
      }),
    ...(journal.data?.entries ?? [])
      .filter((e) => e.decision.symbol === info.symbol)
      .map(({ id, decision, outcome, void: voided }) => {
        const on = localDate(decision.time, info.timezone);
        return {
          on,
          row: (
            <Row
              key={id}
              title="Open this decision in the Trade plan"
              go={() => {
                ui().openRow({ place: 'journal', id });
              }}
            >
              <span>{formatDay(on)}</span>
              <span className={today.main}>Decision: {decision.side}</span>
              <Badge>{decision.entered ? 'Entered' : 'Skipped'}</Badge>
              <span className={today.muted}>
                {voided !== null ? 'Voided' : outcome === null ? 'Open' : OUTCOMES[outcome.code]}
              </span>
              {voided === null && outcome?.r != null && (
                <Gain
                  value={outcome.r}
                  text={`${format(outcome.r, 'number', { signed: true })}R`}
                />
              )}
            </Row>
          ),
        };
      }),
  ].sort((a, b) => (a.on < b.on ? 1 : a.on > b.on ? -1 : 0));
  const parts = [page, transactions, journal];
  // Counted, and called empty, only when all of it was read.
  const whole = parts.every((p) => p.data !== undefined);
  return (
    <Card
      title={
        whole && rows.length > 0 ? `What you did · ${format(rows.length, 'count')}` : 'What you did'
      }
    >
      <Failed error={transactions.error ?? page.error} what="The transactions could not be read" />
      <Failed error={journal.error} what="The decisions could not be read" />
      {rows.length > 0 && (
        <FirstRows rows={rows.map((r) => r.row)} what="transactions and decisions" />
      )}
      {parts.some((p) => p.isPending) && <Skeleton label="Reading what you did…" />}
      {whole && rows.length === 0 && <p className={day.note}>No transaction and no decision.</p>}
    </Card>
  );
}
