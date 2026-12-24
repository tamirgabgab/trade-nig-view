import { Trash2, WalletCards } from 'lucide-react';
import { useState } from 'react';
import { createPortal } from 'react-dom';

import {
  transactionIn,
  useAddTransaction,
  useDeleteAccount,
  useDeleteTransaction,
  useLedgerAccounts,
  useLedgerBaskets,
  useLedgerHoldings,
  useLedgerImports,
  useLedgerOverview,
  useLedgerSplits,
  useLedgerTerms,
  useLedgerTheses,
  useLedgerTransactions,
  useUndoImport,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerImported,
  type LedgerTransaction,
} from '../api/ledger.ts';
import { errorText } from '../api/client.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { PageEmpty } from '../components/PageEmpty.tsx';
import { format } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import planner from '../planner/Planner.module.css';
import { PAGE_TABS, usePageTab, type PageTab } from '../routes.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { AccountDialog } from './AccountDialog.tsx';
import { AllocationTab } from './AllocationTab.tsx';
import { BasketDialog } from './BasketDialog.tsx';
import { DecisionsTab } from './DecisionsTab.tsx';
import { EmployerShares } from './EmployerShares.tsx';
import { Failed } from './Failed.tsx';
import { GoalsTab } from './GoalsTab.tsx';
import { HoldingsTable } from './HoldingsTable.tsx';
import { ImportDialog } from './ImportDialog.tsx';
import { IncomeTab } from './IncomeTab.tsx';
import { LedgerHealth } from './LedgerHealth.tsx';
import { NetWorthTab } from './NetWorthTab.tsx';
import { ACCOUNT_KINDS, BASKET_KINDS, KIND_LABELS, money } from './ledgerView.ts';
import { PerformanceTab } from './PerformanceTab.tsx';
import styles from './Portfolio.module.css';
import { PortfolioHeadline } from './PortfolioHeadline.tsx';
import { removeWithUndo } from './removeWithUndo.ts';
import { PricesDialog } from './PricesDialog.tsx';
import { RiskTab } from './RiskTab.tsx';
import { StressTab } from './StressTab.tsx';
import { TermsDialog } from './TermsDialog.tsx';
import { Theses } from './Theses.tsx';
import { TransactionDialog, type TransactionSeed } from './TransactionDialog.tsx';
import { useEmployer } from './useEmployer.ts';
import { Warnings } from './Warnings.tsx';

type Open =
  | { dialog: 'account' }
  | { dialog: 'import' }
  | { dialog: 'transaction'; seed: TransactionSeed }
  | { dialog: 'basket'; account: LedgerAccount }
  | { dialog: 'terms'; account: LedgerAccount }
  | { dialog: 'prices'; symbol: string; currency: LedgerCurrency };
/** The tabs of the account chosen; the others are always of the whole portfolio. */
const BY_ACCOUNT: readonly PageTab<'portfolio'>[] = ['holdings', 'performance', 'decisions'];

/** The real portfolio's ledger (XY12, ADR 0190): marked "Real", apart from Agents' paper
 *  accounts. Typed or imported from a file; nothing here reaches a broker, and Claude reads it
 *  only with XY16's switch on. Above the tabs, its value and what it made (QW4). The Holdings tab: the ledger's health (RM4), units and cost, the
 *  employer's shares (RM10) and why each holding was bought (RM9); the Performance tab: values and
 *  returns (XY13); the Decisions tab: the same money elsewhere (RM7); the Goals tab: the odds of an
 *  amount by a day (RM10). */
export function PortfolioPage({ className }: { className: string | undefined }) {
  const accounts = useLedgerAccounts();
  const holdings = useLedgerHoldings();
  const transactions = useLedgerTransactions();
  const imports = useLedgerImports();
  const [checkSplits, setCheckSplits] = useState(false);
  const splits = useLedgerSplits(checkSplits);
  const employer = useEmployer();
  const said = [...(splits.data?.warnings ?? []), ...(splits.data?.employer ?? [])];
  const [filter, setFilter] = useState<number | null>(null);
  const [open, setOpen] = useState<Open | null>(null);
  const tab = usePageTab('portfolio');
  const baskets = useLedgerBaskets();
  const terms = useLedgerTerms();
  const overview = useLedgerOverview();
  const theses = useLedgerTheses(useSettingsStore((s) => s.portfolio.thesis_months));
  const addTxn = useAddTransaction();
  const deleteTxn = useDeleteTransaction();
  const deleteAccount = useDeleteAccount();
  const undoImport = useUndoImport();
  const showToast = useUiStore((s) => s.showToast);
  const list = accounts.data ?? [];
  const named = new Map(list.map((a) => [a.id, a]));
  const shown = <T extends { account_id: number }>(rows: readonly T[]) =>
    filter === null ? rows : rows.filter((r) => r.account_id === filter);
  const first = filter ?? list[0]?.id;
  // Holdings opens by `isFetched`, true after an error too: `isPending` would close it again when
  // a part of it reads the failed query once more, and so on without an end.
  const byAccount = BY_ACCOUNT.includes(tab);
  const chosen = byAccount && filter !== null ? named.get(filter) : undefined;

  const removeTxn = (t: LedgerTransaction) => {
    removeWithUndo(
      `Deleted the ${KIND_LABELS[t.kind].toLowerCase()} of ${formatDay(t.day)}`,
      () => deleteTxn.mutateAsync(t.id),
      () => addTxn.mutateAsync(transactionIn(t)),
    );
  };
  const imported = (done: LedgerImported) => {
    showToast(
      `Imported ${format(done.saved, 'count')} rows, skipped ${format(done.skipped, 'count')}`,
      () => {
        undoImport.mutate(done.import_id, {
          onError: (e) => {
            showToast(errorText(e));
          },
        });
      },
    );
  };
  const askDelete = (a: LedgerAccount) => {
    useUiStore.getState().setAsk({
      title: `Delete ${a.name}`,
      message: `Delete the account ${a.name} with every transaction and import of it, and the targets by account if they name it? This cannot be undone.`,
      confirmLabel: `Delete ${a.name}`,
      run: () => {
        deleteAccount.mutate(a.id);
        setFilter(null);
      },
    });
  };

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Portfolio">
      <PageHeader
        title="Portfolio"
        guide="guide-portfolio"
        actions={
          <>
            <Badge
              tone="warning"
              title="Your real holdings, typed or imported: not a paper account"
            >
              Real
            </Badge>
            <Button
              onClick={() => {
                setOpen({ dialog: 'account' });
              }}
            >
              Add account
            </Button>
            <Button
              disabled={first === undefined}
              onClick={() => {
                if (first !== undefined)
                  setOpen({ dialog: 'transaction', seed: { account_id: first } });
              }}
            >
              Add transaction
            </Button>
            <Button
              disabled={first === undefined}
              onClick={() => {
                setOpen({ dialog: 'import' });
              }}
            >
              Import CSV
            </Button>
          </>
        }
      />
      <div className={styles.page}>
        <Failed error={accounts.error} />
        {accounts.data === undefined ? (
          accounts.error === null && <Skeleton label="Reading your portfolio…" />
        ) : list.length === 0 ? (
          <>
            <PageEmpty
              icon={<WalletCards size={28} />}
              action={{
                label: 'Add account',
                onClick: () => {
                  setOpen({ dialog: 'account' });
                },
              }}
            >
              Your real portfolio: add an account, then type its transactions or import your
              broker&apos;s CSV. Nothing here reaches a broker.
            </PageEmpty>
            {(employer.data?.awards ?? []).length > 0 && <EmployerShares />}
          </>
        ) : (
          <>
            <PortfolioHeadline
              account={chosen?.id ?? null}
              name={
                chosen?.name ??
                (list.some((a) => a.kind === 'model') ? 'Every real account' : 'All accounts')
              }
            />
            <Tabs
              id="portfolio"
              label="Portfolio views"
              tabs={PAGE_TABS.portfolio}
              value={tab}
              onChange={(next) => {
                useUiStore.getState().setPageTab('portfolio', next);
              }}
            />
            <div {...tabPanel('portfolio', tab)} className={styles.panel}>
              {byAccount && (
                <div className={styles.bar}>
                  <label className={styles.field}>
                    Account
                    <select
                      value={filter ?? ''}
                      onChange={(e) => {
                        setFilter(e.target.value === '' ? null : Number(e.target.value));
                      }}
                    >
                      <option value="">All accounts</option>
                      {list.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.name} ({ACCOUNT_KINDS[a.kind]}, {a.currency})
                        </option>
                      ))}
                    </select>
                  </label>
                  {chosen !== undefined && (
                    <>
                      <Button
                        variant="danger"
                        onClick={() => {
                          askDelete(chosen);
                        }}
                      >
                        Delete account
                      </Button>
                      {BASKET_KINDS.has(chosen.kind) && (
                        <Button
                          onClick={() => {
                            setOpen({ dialog: 'basket', account: chosen });
                          }}
                        >
                          Set basket
                        </Button>
                      )}
                      <Button
                        disabled={terms.data === undefined} // its fields start from the saved terms
                        onClick={() => {
                          setOpen({ dialog: 'terms', account: chosen });
                        }}
                      >
                        Fees &amp; tax
                      </Button>
                    </>
                  )}
                  {tab === 'holdings' && (
                    <Button
                      onClick={() => {
                        setCheckSplits(true);
                        void splits.refetch();
                      }}
                    >
                      Check splits
                    </Button>
                  )}
                </div>
              )}
              {tab === 'performance' ? (
                <PerformanceTab account={filter} accounts={list} />
              ) : tab === 'decisions' ? (
                <DecisionsTab account={filter} accounts={list} />
              ) : tab === 'allocation' ? (
                <AllocationTab accounts={list} />
              ) : tab === 'risk' ? (
                <RiskTab />
              ) : tab === 'stress' ? (
                <StressTab />
              ) : tab === 'income' ? (
                <IncomeTab />
              ) : tab === 'worth' ? (
                <NetWorthTab />
              ) : tab === 'goals' ? (
                <GoalsTab />
              ) : !(holdings.isFetched && transactions.isFetched && overview.isFetched) ? (
                <Skeleton label="Reading your holdings…" />
              ) : (
                <>
                  <Failed error={holdings.error ?? transactions.error} />
                  <LedgerHealth
                    accounts={named}
                    onFix={(fix) => {
                      setOpen(
                        'prices' in fix
                          ? { dialog: 'prices', symbol: fix.prices, currency: fix.currency }
                          : { dialog: 'transaction', seed: fix },
                      );
                    }}
                  />
                  {checkSplits && (
                    <section className={styles.section} aria-label="Split proposals">
                      <h2 className={styles.heading}>Splits to confirm</h2>
                      {splits.isFetching && <p className={styles.note}>Reading Yahoo’s splits…</p>}
                      <Warnings of={said} />
                      {splits.data?.proposals.length === 0 && said.length === 0 && (
                        <p className={styles.note}>
                          No split is missing since the first trade of any symbol.
                        </p>
                      )}
                      {shown(splits.data?.proposals ?? []).map((p) => (
                        <p
                          key={`${String(p.account_id)}-${p.symbol}-${p.day}`}
                          className={styles.note}
                        >
                          {p.symbol} split {format(p.ratio, 'ratio')} for 1 on {formatDay(p.day)} (
                          {named.get(p.account_id)?.name}){' '}
                          <Button
                            size="sm"
                            onClick={() => {
                              setOpen({
                                dialog: 'transaction',
                                seed: {
                                  account_id: p.account_id,
                                  kind: 'split',
                                  symbol: p.symbol,
                                  day: p.day,
                                  ratio: p.ratio,
                                  currency: p.currency,
                                },
                              });
                            }}
                          >
                            Add split
                          </Button>
                        </p>
                      ))}
                    </section>
                  )}

                  {holdings.data !== undefined && (
                    <HoldingsTable
                      holdings={shown(holdings.data.holdings)}
                      accountOf={
                        filter === null && list.length > 1
                          ? (id) => named.get(id)?.name ?? ''
                          : null
                      }
                      warnings={holdings.data.warnings}
                      onPrices={({ symbol, currency }) => {
                        setOpen({ dialog: 'prices', symbol, currency });
                      }}
                    />
                  )}

                  {!(employer.isFetched && theses.isFetched && imports.isFetched) ? (
                    <Skeleton label="Reading the rest…" />
                  ) : (
                    <>
                      <EmployerShares />

                      <Theses />

                      {holdings.data !== undefined && (
                        <section className={styles.section} aria-label="Cash and balances">
                          <h2 className={styles.heading}>Cash and balances</h2>
                          <table className={planner.table} aria-label="Cash and balances">
                            <thead>
                              <tr>
                                <th scope="col">Account</th>
                                <th scope="col">What</th>
                                <th scope="col" className={styles.num}>
                                  Amount
                                </th>
                              </tr>
                            </thead>
                            <tbody>
                              {shown(holdings.data.cash).map((c) => (
                                <tr key={`${String(c.account_id)}-${c.currency}`}>
                                  <td>{named.get(c.account_id)?.name}</td>
                                  <td>Cash in {c.currency}</td>
                                  <td className={styles.num}>{money(c.amount, c.currency)}</td>
                                </tr>
                              ))}
                              {shown(holdings.data.balances).map((b) => (
                                <tr key={`b-${String(b.account_id)}`}>
                                  <td>{named.get(b.account_id)?.name}</td>
                                  <td>Balance on {formatDay(b.day)}</td>
                                  <td className={styles.num}>{money(b.amount, b.currency)}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </section>
                      )}

                      {transactions.data !== undefined && (
                        <section className={styles.section} aria-label="Transactions">
                          <h2 className={styles.heading}>Transactions</h2>
                          <table className={planner.table} aria-label="Transactions">
                            <thead>
                              <tr>
                                <th scope="col">Date</th>
                                <th scope="col">Account</th>
                                <th scope="col">Kind</th>
                                <th scope="col">Symbol</th>
                                <th scope="col" className={styles.num}>
                                  Units
                                </th>
                                <th scope="col" className={styles.num}>
                                  Price
                                </th>
                                <th scope="col" className={styles.num}>
                                  Amount
                                </th>
                                <th scope="col" className={styles.num}>
                                  Commission
                                </th>
                                <th scope="col" className={styles.num}>
                                  Tax
                                </th>
                                <th scope="col">Note</th>
                                <th scope="col">
                                  <span className="visually-hidden">Delete</span>
                                </th>
                              </tr>
                            </thead>
                            <tbody>
                              {shown(transactions.data).map((t) => (
                                <tr key={t.id}>
                                  <td>
                                    {formatDay(t.day)}{' '}
                                    {t.warning !== null && (
                                      <Badge tone="warning" title={datesIn(t.warning)}>
                                        Closed
                                      </Badge>
                                    )}
                                  </td>
                                  <td>{named.get(t.account_id)?.name}</td>
                                  <td>{KIND_LABELS[t.kind]}</td>
                                  <td>{t.symbol ?? ''}</td>
                                  <td className={styles.num}>
                                    {t.kind === 'split'
                                      ? `×${format(t.ratio, 'ratio')}`
                                      : t.units === null
                                        ? ''
                                        : format(t.units, 'quantity')}
                                  </td>
                                  <td className={styles.num}>
                                    {t.price === null ? '' : money(t.price, t.currency)}
                                  </td>
                                  <td className={styles.num}>
                                    {money(t.amount, t.currency)}
                                    {t.kind === 'fx' &&
                                      t.to_currency !== null &&
                                      ` → ${money(t.to_amount, t.to_currency)}`}
                                  </td>
                                  <td className={styles.num}>
                                    {t.fee === 0 ? '' : money(t.fee, t.currency)}
                                  </td>
                                  <td className={styles.num}>
                                    {t.tax === 0 ? '' : money(t.tax, t.currency)}
                                  </td>
                                  <td dir="auto">{t.note}</td>
                                  <td>
                                    <IconButton
                                      label={`Delete the ${KIND_LABELS[t.kind].toLowerCase()} of ${formatDay(t.day)}`}
                                      icon={<Trash2 size={14} />}
                                      onClick={() => {
                                        removeTxn(t);
                                      }}
                                    />
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </section>
                      )}

                      {shown(imports.data ?? []).length > 0 && (
                        <section className={styles.section} aria-label="Imports">
                          <h2 className={styles.heading}>Imports</h2>
                          {shown(imports.data ?? []).map((i) => (
                            <p key={i.id} className={styles.note}>
                              {i.file_name}: {format(i.rows, 'count')} rows into{' '}
                              {named.get(i.account_id)?.name}{' '}
                              <Button
                                size="sm"
                                onClick={() => {
                                  undoImport.mutate(i.id, {
                                    onError: (e) => {
                                      showToast(errorText(e));
                                    },
                                  });
                                }}
                              >
                                Undo import
                              </Button>
                            </p>
                          ))}
                        </section>
                      )}
                    </>
                  )}
                </>
              )}
            </div>
          </>
        )}
      </div>
      {/* Over the page's stacking context (its z-index 50), as the app's other dialogs. */}
      {open !== null &&
        createPortal(
          <>
            {open.dialog === 'basket' && (
              <BasketDialog
                account={open.account}
                basket={baskets.data?.[String(open.account.id)]}
                onClose={() => {
                  setOpen(null);
                }}
              />
            )}
            {open.dialog === 'terms' && terms.data !== undefined && (
              <TermsDialog
                account={open.account}
                terms={terms.data[String(open.account.id)]}
                onClose={() => {
                  setOpen(null);
                }}
              />
            )}
            {open.dialog === 'prices' && (
              <PricesDialog
                symbol={open.symbol}
                currency={open.currency}
                onClose={() => {
                  setOpen(null);
                }}
              />
            )}
            {open.dialog === 'account' && (
              <AccountDialog
                onClose={(made) => {
                  setOpen(null);
                  if (made !== undefined) setFilter(made.id);
                }}
              />
            )}
            {open.dialog === 'transaction' && (
              <TransactionDialog
                accounts={list}
                seed={open.seed}
                onClose={() => {
                  setOpen(null);
                }}
              />
            )}
            {open.dialog === 'import' && first !== undefined && (
              <ImportDialog
                accounts={list}
                account={first}
                onClose={(done) => {
                  setOpen(null);
                  if (done !== undefined) imported(done);
                }}
              />
            )}
          </>,
          document.body,
        )}
    </section>
  );
}
