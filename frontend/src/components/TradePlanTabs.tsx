import { useState } from 'react';

import { SetupHistoryPanel } from './SetupHistoryPanel.tsx';
import { Tabs } from './Tabs.tsx';
import { TradePlanPanel } from './TradePlanPanel.tsx';

const TABS = [
  ['plan', 'Plan'],
  ['history', 'History'],
] as const;

/** The Trade plan tab: the drawing's plan (P3 T1) and its setup's own history (DT1, ADR 0121);
 *  both stay mounted, so a Run's result survives a look at the plan. */
export function TradePlanTabs() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('plan');
  return (
    <>
      <Tabs
        id="trade-plan"
        label="Trade plan views"
        tabs={TABS}
        value={tab}
        onChange={setTab}
        perTab
      />
      {TABS.map(([each]) => (
        <div
          key={each}
          role="tabpanel"
          id={`trade-plan-panel-${each}`}
          aria-labelledby={`trade-plan-tab-${each}`}
          hidden={each !== tab}
        >
          {each === 'plan' ? <TradePlanPanel /> : <SetupHistoryPanel />}
        </div>
      ))}
    </>
  );
}
