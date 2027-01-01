import { Ellipsis } from 'lucide-react';
import { useRef, useState } from 'react';

import { useLedgerAccounts, useLedgerHoldings, useLedgerOverview } from '../api/ledger.ts';
import { IconButton } from '../components/IconButton.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import planner from '../planner/Planner.module.css';
import { AccountSelect } from '../portfolio/AccountSelect.tsx';
import { Failed } from '../portfolio/Failed.tsx';
import { BY_ACCOUNT, LONG_TABS } from '../portfolio/ledgerView.ts';
import { PortfolioHeadline } from '../portfolio/PortfolioHeadline.tsx';
import { PortfolioTab } from '../portfolio/PortfolioTab.tsx';
import { SectionJumps } from '../portfolio/SectionJumps.tsx';
import { Theses } from '../portfolio/Theses.tsx';
import { useSectionGo } from '../portfolio/useSectionGo.ts';
import { PAGE_TABS, usePageTab, type PageTab } from '../routes.ts';
import { usePortfolioScope } from '../store/portfolioScopeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Choices } from './Choices.tsx';
import styles from './Phone.module.css';
import { PhoneHoldings } from './PhoneHoldings.tsx';
import { PhoneTransactions } from './PhoneTransactions.tsx';

type Tab = PageTab<'portfolio'>;
/** The tabs made for a phone (the user's choice, 2027-01-01); the others open from a list. */
const TABS: readonly (readonly [Tab, string])[] = [
  ['holdings', 'Holdings'],
  ['performance', 'Performance'],
  ['worth', 'Net worth'],
  ['income', 'Income'],
];
const OTHERS = PAGE_TABS.portfolio.filter(([id]) => !TABS.some(([tab]) => tab === id));

/**
 * The real portfolio on the phone (PH2, ADR 0321): its value and gains, then a tab. Read only: what
 * adds, imports or changes is the computer's.
 */
export function PhonePortfolio({ className }: { className: string | undefined }) {
  const accounts = useLedgerAccounts();
  const holdings = useLedgerHoldings();
  const overview = useLedgerOverview();
  const account = usePortfolioScope((s) => s.account);
  const tab = usePageTab('portfolio');
  const [listing, setListing] = useState(false);
  const page = useRef<HTMLElement>(null);
  useSectionGo(page);
  const list = accounts.data ?? [];
  const go = (next: Tab) => {
    useUiStore.getState().setPageTab('portfolio', next);
  };
  const byAccount = BY_ACCOUNT.includes(tab);
  const chosen = byAccount ? list.find((a) => a.id === account) : undefined;
  const other = OTHERS.find(([id]) => id === tab)?.[1];
  return (
    <section ref={page} className={[planner.shell, className].join(' ')} aria-label="Portfolio">
      <div className={styles.page}>
        <Failed error={accounts.error} />
        {accounts.data === undefined ? (
          accounts.error === null && <Skeleton label="Reading your portfolio…" />
        ) : list.length === 0 ? (
          <p>No portfolio yet: add an account on the computer.</p>
        ) : (
          <>
            <PortfolioHeadline
              account={chosen?.id ?? null}
              name={
                chosen?.name ??
                (list.some((a) => a.kind === 'model') ? 'Every real account' : 'All accounts')
              }
            />
            <div className={styles.tabs}>
              <Tabs id="portfolio" label="Portfolio views" tabs={TABS} value={tab} onChange={go} />
              <IconButton
                label="More of the portfolio"
                tooltipSide="bottom-end"
                aria-haspopup="dialog"
                pressed={other !== undefined}
                icon={<Ellipsis size={20} />}
                onClick={() => {
                  setListing(true);
                }}
              />
            </div>
            {other !== undefined && <h2 className={styles.heading}>{other}</h2>}
            <div {...tabPanel('portfolio', tab)}>
              {LONG_TABS.includes(tab) && tab !== 'holdings' && (
                <SectionJumps key={tab} tab={other ?? 'Income'} />
              )}
              {byAccount && list.length > 1 && (
                <AccountSelect
                  value={account}
                  accounts={list}
                  onChange={(next) => {
                    usePortfolioScope.setState({ account: next });
                  }}
                />
              )}
              {tab !== 'holdings' ? (
                <PortfolioTab tab={tab} account={account} accounts={list} />
              ) : holdings.data === undefined || !overview.isFetched ? (
                <>
                  <Failed error={holdings.error} />
                  {holdings.error === null && <Skeleton label="Reading your holdings…" />}
                </>
              ) : (
                <>
                  <PhoneHoldings
                    data={holdings.data}
                    overview={overview.data}
                    accounts={list}
                    account={account}
                  />
                  <PhoneTransactions account={chosen?.id ?? null} accounts={list} />
                  <Theses />
                </>
              )}
            </div>
          </>
        )}
      </div>
      {listing && (
        <Choices
          title="More of the portfolio"
          choices={OTHERS.map(([id, name]) => [
            name,
            () => {
              go(id);
            },
          ])}
          onClose={() => {
            setListing(false);
          }}
        />
      )}
    </section>
  );
}
