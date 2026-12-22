import { useEffect } from 'react';

import { useLedgerIssuers } from '../api/ledger.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import { Tabs } from '../components/Tabs.tsx';
import { PAGE_TABS, usePageTab } from '../routes.ts';
import { useIssuerStore } from '../store/issuerStore.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Planner.module.css';
import { PlannerCompare } from './PlannerCompare.tsx';
import { PlannerEquity } from './PlannerEquity.tsx';
import { PlannerHome } from './PlannerHome.tsx';
import { PlannerMarket } from './PlannerMarket.tsx';
import { PlannerTrack } from './PlannerTrack.tsx';
import { PlannerWithdraw } from './PlannerWithdraw.tsx';

/** Each tab's section of the user guide, for the `?`. */
const GUIDE = {
  market: 'guide-planner#market',
  home: 'guide-planner#apartment',
  compare: 'guide-planner#compare',
  withdraw: 'guide-planner#withdraw',
  equity: 'guide-planner#equity',
  track: 'guide-planner#track',
} as const;

/**
 * The planner (Phase H): a market account, an apartment, their comparison, withdrawals, the
 * employee's equity (ES2) and a withdrawal plan against reality (TY10), each on its own tab. All stay mounted, so a tab keeps its results while another one is looked at.
 */
export function PlannerPage({ className }: { className: string | undefined }) {
  const tab = usePageTab('planner');
  // The results of a tab belong to the forms they were run with: another option on screen, or a
  // loaded scenario, starts the two tabs again.
  const forms = usePlannerStore((s) => `${s.slot}:${String(s.loads)}`);
  // The Withdraw tab shows both options' results at once, and holds the switch between them: only
  // a loaded scenario starts it again.
  const loads = usePlannerStore((s) => s.loads);
  const issuers = useLedgerIssuers().data;
  useEffect(() => {
    if (issuers !== undefined) useIssuerStore.setState({ issuers });
  }, [issuers]);
  return (
    <section className={[styles.shell, className].join(' ')} aria-label="Planner">
      <PageHeader
        title="Planner"
        tabs={
          <Tabs
            id="planner"
            label="Planner sides"
            tabs={PAGE_TABS.planner}
            value={tab}
            perTab
            onChange={(id) => {
              useUiStore.getState().setPageTab('planner', id);
            }}
          />
        }
        guide={GUIDE[tab]}
      />
      <PlannerMarket key={`market:${forms}`} hidden={tab !== 'market'} />
      <PlannerHome key={`home:${forms}`} hidden={tab !== 'home'} />
      <PlannerCompare hidden={tab !== 'compare'} />
      <PlannerWithdraw key={`withdraw:${String(loads)}`} hidden={tab !== 'withdraw'} />
      <PlannerEquity hidden={tab !== 'equity'} />
      <PlannerTrack hidden={tab !== 'track'} />
    </section>
  );
}
