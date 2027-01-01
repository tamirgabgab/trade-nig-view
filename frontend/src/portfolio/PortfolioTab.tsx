import type { LedgerAccount } from '../api/ledger.ts';
import type { PageTab } from '../routes.ts';
import { AllocationTab } from './AllocationTab.tsx';
import { DecisionsTab } from './DecisionsTab.tsx';
import { GoalsTab } from './GoalsTab.tsx';
import { IncomeTab } from './IncomeTab.tsx';
import { NetWorthTab } from './NetWorthTab.tsx';
import { PerformanceTab } from './PerformanceTab.tsx';
import { RiskTab } from './RiskTab.tsx';
import { StressTab } from './StressTab.tsx';

/** The portfolio's tabs but Holdings, on the computer and on the phone (PH2). `account`: the one
 *  chosen, for the tabs that are of one. */
export function PortfolioTab({
  tab,
  account,
  accounts,
}: {
  tab: Exclude<PageTab<'portfolio'>, 'holdings'>;
  account: number | null;
  accounts: readonly LedgerAccount[];
}) {
  switch (tab) {
    case 'performance':
      return <PerformanceTab account={account} accounts={accounts} />;
    case 'decisions':
      return <DecisionsTab account={account} accounts={accounts} />;
    case 'allocation':
      return <AllocationTab accounts={accounts} />;
    case 'risk':
      return <RiskTab />;
    case 'stress':
      return <StressTab />;
    case 'income':
      return <IncomeTab />;
    case 'worth':
      return <NetWorthTab />;
    case 'goals':
      return <GoalsTab />;
  }
}
