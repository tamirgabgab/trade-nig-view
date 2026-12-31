import { useState } from 'react';

import { useLedgerIssuers } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { Tabs } from '../components/Tabs.tsx';
import { PAGE_TABS, usePageTab } from '../routes.ts';
import { usePlannerStore } from '../store/plannerStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { PlannerHindsight } from './hindsight/PlannerHindsight.tsx';
import { PlannerMortgage } from './mortgage/PlannerMortgage.tsx';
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
  hindsight: 'guide-planner#hindsight',
  home: 'guide-planner#apartment',
  mortgage: 'guide-planner#mortgage',
  compare: 'guide-planner#compare',
  withdraw: 'guide-planner#withdraw',
  equity: 'guide-planner#equity',
  track: 'guide-planner#track',
} as const;

/**
 * The planner (Phase H): a market account, the best route in hindsight (MX3a), an apartment, a mortgage repaid early or not (MG2),
 * the comparison of the first and the third, withdrawals, the employee's equity (ES2) and a withdrawal plan against reality (TY10), each on its own tab. All stay mounted, so a tab keeps its results while another one is looked at.
 */
export function PlannerPage({ className }: { className: string | undefined }) {
  const tab = usePageTab('planner');
  // The results of a tab belong to the forms they were run with: another option on screen, or a
  // loaded scenario, starts the two tabs again.
  const forms = usePlannerStore((s) => `${s.slot}:${String(s.loads)}`);
  // The Withdraw tab shows both options' results at once, and holds the switch between them: only
  // a loaded scenario starts it again.
  const loads = usePlannerStore((s) => s.loads);
  // A plan's request carries what the user confirmed in Income & tax: the tabs open once it was
  // read (or could not be), and from then on they stay, with their results.
  const issuers = useLedgerIssuers();
  const [open, setOpen] = useState(false);
  if (!open && issuers.isFetchedAfterMount) setOpen(true);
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
      {issuers.isError && (
        <p className={styles.warning}>
          The kinds and countries confirmed in Portfolio › Income & tax could not be read: losses
          are set off by the app’s suggestion.{' '}
          <Button size="sm" onClick={() => void issuers.refetch()}>
            Try again
          </Button>
        </p>
      )}
      {!open ? (
        <p className={styles.note}>Reading what you confirmed in Income & tax…</p>
      ) : (
        <>
          <PlannerMarket key={`market:${forms}`} hidden={tab !== 'market'} />
          <PlannerHindsight hidden={tab !== 'hindsight'} />
          <PlannerHome key={`home:${forms}`} hidden={tab !== 'home'} />
          <PlannerMortgage hidden={tab !== 'mortgage'} />
          <PlannerCompare hidden={tab !== 'compare'} />
          <PlannerWithdraw key={`withdraw:${String(loads)}`} hidden={tab !== 'withdraw'} />
          <PlannerEquity hidden={tab !== 'equity'} />
          <PlannerTrack hidden={tab !== 'track'} />
        </>
      )}
    </section>
  );
}
