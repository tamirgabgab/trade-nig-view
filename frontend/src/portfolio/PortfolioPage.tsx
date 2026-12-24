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
  useLedgerIfSold,
  useLedgerImports,
  useLedgerSplits,
  useLedgerTerms,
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
import { PageEmpty } from '../components/PageEmpty.tsx';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { IconButton } from '../components/IconButton.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { SymbolButton } from '../components/SymbolButton.tsx';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import shell from '../components/ModalShell.module.css';
import planner from '../planner/Planner.module.css';
import { useUiStore } from '../store/uiStore.ts';
import { AccountDialog } from './AccountDialog.tsx';
import { AllocationTab } from './AllocationTab.tsx';
import { BasketDialog } from './BasketDialog.tsx';
import { DecisionsTab } from './DecisionsTab.tsx';
import { EmployerShares } from './EmployerShares.tsx';
import { GoalsTab } from './GoalsTab.tsx';
import { ImportDialog } from './ImportDialog.tsx';
import { IncomeTab } from './IncomeTab.tsx';
import { LedgerHealth } from './LedgerHealth.tsx';
import { NetWorthTab } from './NetWorthTab.tsx';
import { ACCOUNT_KINDS, BASKET_KINDS, holdingId, KIND_LABELS, money } from './ledgerView.ts';
import { PerformanceTab } from './PerformanceTab.tsx';
import styles from './Portfolio.module.css';
import { removeWithUndo } from './removeWithUndo.ts';
import { PricesDialog } from './PricesDialog.tsx';
import { RiskTab } from './RiskTab.tsx';
import { StressTab } from './StressTab.tsx';
import { TermsDialog } from './TermsDialog.tsx';
import { Theses } from './Theses.tsx';
import { TransactionDialog, type TransactionSeed } from './TransactionDialog.tsx';
import { useEmployer } from './useEmployer.ts';
import { useTaxKey } from './useTaxKey.ts';

type Open =
  | { dialog: 'account' }
  | { dialog: 'import' }
  | { dialog: 'transaction'; seed: TransactionSeed }
  | { dialog: 'basket'; account: LedgerAccount }
  | { dialog: 'terms'; account: LedgerAccount }
  | { dialog: 'prices'; symbol: string; currency: LedgerCurrency };
const TABS = [
  ['holdings', 'Holdings'],
  ['performance', 'Performance'],
  ['decisions', 'Decisions'],
  ['allocation', 'Allocation'],
  ['risk', 'Risk'],
  ['stress', 'Stress'],
  ['income', 'Income & tax'],
  ['worth', 'Net worth'],
  ['goals', 'Goals'],
] as const;
type Tab = (typeof TABS)[number][0];

/** The real portfolio's ledger (XY12, ADR 0190): marked "Real", apart from Agents' paper
 *  accounts. Typed or imported from a file; nothing here reaches a broker, and Claude reads it
 *  only with XY16's switch on. The Holdings tab: the ledger's health (RM4), units and cost, the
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
  const kept = useUiStore((s) => s.pageTabs.portfolio);
  const tab: Tab = TABS.find(([id]) => id === kept)?.[0] ?? 'holdings';
  const baskets = useLedgerBaskets();
  const terms = useLedgerTerms();
  const ifSold = useLedgerIfSold(useTaxKey());
  const soldRow = (h: { account_id: number; symbol: string }) =>
    ifSold.data?.holdings.find((r) => r.account_id === h.account_id && r.symbol === h.symbol);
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
  const failed = [accounts, holdings, transactions].find((q) => q.error !== null)?.error;

  const removeTxn = (t: LedgerTransaction) => {
    removeWithUndo(
      `Deleted the ${KIND_LABELS[t.kind].toLowerCase()} of ${t.day}`,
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
        {failed !== undefined && (
          <p className={styles.error} role="alert">
            {errorText(failed)}
          </p>
        )}
        {accounts.data === undefined ? (
          failed === undefined && <Skeleton label="Reading your portfolio…" />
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
            <div className={styles.bar}>
              <label className={styles.field}>
                Account
                <select
                  className={shell.input}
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
              {filter !== null && named.get(filter) !== undefined && (
                <Button
                  variant="danger"
                  onClick={() => {
                    const a = named.get(filter);
                    if (a !== undefined) askDelete(a);
                  }}
                >
                  Delete account
                </Button>
              )}
              {filter !== null && BASKET_KINDS.has(named.get(filter)?.kind ?? 'cash') && (
                <Button
                  onClick={() => {
                    const a = named.get(filter);
                    if (a !== undefined) setOpen({ dialog: 'basket', account: a });
                  }}
                >
                  Set basket
                </Button>
              )}
              {filter !== null && named.get(filter) !== undefined && (
                <Button
                  disabled={terms.data === undefined} // its fields start from the saved terms
                  onClick={() => {
                    const a = named.get(filter);
                    if (a !== undefined) setOpen({ dialog: 'terms', account: a });
                  }}
                >
                  Fees &amp; tax
                </Button>
              )}
              <Button
                onClick={() => {
                  setCheckSplits(true);
                  void splits.refetch();
                }}
              >
                Check splits
              </Button>
            </div>
            <Tabs
              id="portfolio"
              label="Portfolio views"
              tabs={TABS}
              value={tab}
              onChange={(next) => {
                useUiStore.getState().setPageTab('portfolio', next);
              }}
            />
            <div {...tabPanel('portfolio', tab)} className={styles.panel}>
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
              ) : failed === undefined &&
                (holdings.data === undefined || transactions.data === undefined) ? (
                <Skeleton label="Reading your holdings…" />
              ) : (
                <>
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
                      {said.map((w) => (
                        <p key={w} className={styles.warning}>
                          {w}
                        </p>
                      ))}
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
                          {p.symbol} split {format(p.ratio, 'ratio')} for 1 on {p.day} (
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
                    <section className={styles.section} aria-label="Holdings">
                      <h2 className={styles.heading}>Holdings</h2>
                      <p className={styles.note}>
                        Cost is first in, first out, with the buy commissions, in shekels at the
                        rate of each lot’s day. Tax if sold is what selling that holding alone today
                        would add to this year’s tax (below 0: would save); Net worth has it for all
                        of them together.
                      </p>
                      {ifSold.error !== null && (
                        <p className={styles.warning}>
                          Value, gain and tax if sold: {ifSold.error.message}
                        </p>
                      )}
                      {[
                        ...new Set([...holdings.data.warnings, ...(ifSold.data?.warnings ?? [])]),
                      ].map((w) => (
                        <p key={w} className={styles.warning}>
                          {w}
                        </p>
                      ))}
                      <table className={planner.table} aria-label="Holdings">
                        <thead>
                          <tr>
                            <th scope="col">Account</th>
                            <th scope="col">Symbol</th>
                            <th scope="col" className={styles.num}>
                              Units
                            </th>
                            <th scope="col" className={styles.num}>
                              Average cost
                            </th>
                            <th scope="col" className={styles.num}>
                              Cost
                            </th>
                            <th scope="col" className={styles.num}>
                              Average cost (₪)
                            </th>
                            <th scope="col" className={styles.num}>
                              Cost (₪)
                            </th>
                            <th scope="col" className={styles.num}>
                              Lots
                            </th>
                            <th scope="col" className={styles.num}>
                              Value (₪)
                            </th>
                            <th scope="col" className={styles.num}>
                              Gain (₪)
                            </th>
                            <th scope="col" className={styles.num}>
                              Tax if sold (₪)
                            </th>
                            <td />
                          </tr>
                        </thead>
                        <tbody>
                          {shown(holdings.data.holdings).map((h) => (
                            <tr key={holdingId(h)}>
                              <td>{named.get(h.account_id)?.name}</td>
                              <td title={h.name ?? undefined}>
                                {h.has_bars ? (
                                  <SymbolButton symbol={h.chart_symbol} text={h.symbol} />
                                ) : (
                                  <>
                                    {h.symbol}{' '}
                                    <Badge title="Outside the universe: no bars; its value uses your prices">
                                      No bars
                                    </Badge>{' '}
                                    <Button
                                      size="sm"
                                      aria-label={`Prices of ${h.symbol}`}
                                      onClick={() => {
                                        setOpen({
                                          dialog: 'prices',
                                          symbol: h.symbol,
                                          currency: h.currency,
                                        });
                                      }}
                                    >
                                      Prices
                                    </Button>
                                  </>
                                )}
                              </td>
                              <td className={styles.num}>{format(h.units, 'quantity')}</td>
                              <td className={styles.num}>{money(h.average_cost, h.currency)}</td>
                              <td className={styles.num}>{money(h.cost, h.currency)}</td>
                              <td className={styles.num}>{money(h.average_cost_ils, 'ILS')}</td>
                              <td className={styles.num}>{money(h.cost_ils, 'ILS')}</td>
                              <td className={styles.num}>{format(h.lots.length, 'count')}</td>
                              <td className={styles.num}>{money(soldRow(h)?.value, 'ILS')}</td>
                              <td className={styles.num}>
                                <Gain
                                  value={soldRow(h)?.gain}
                                  text={money(soldRow(h)?.gain, 'ILS')}
                                />
                              </td>
                              <td className={styles.num}>{money(soldRow(h)?.tax, 'ILS')}</td>
                              <td>
                                {!h.model && (
                                  <Button
                                    size="sm"
                                    aria-label={`Simulate sale of ${h.symbol}`}
                                    onClick={() => {
                                      useUiStore
                                        .getState()
                                        .openSale({ symbol: h.chart_symbol, row: holdingId(h) });
                                    }}
                                  >
                                    Simulate sale
                                  </Button>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </section>
                  )}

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
                              <td>Balance on {b.day}</td>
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
                                {t.day}{' '}
                                {t.warning !== null && (
                                  <Badge tone="warning" title={t.warning}>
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
                                  label={`Delete the ${KIND_LABELS[t.kind].toLowerCase()} of ${t.day}`}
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
