import { useState } from 'react';

import { SetupHistoryPanel } from './SetupHistoryPanel.tsx';
import { tabPanel } from './tabPanel.ts';
import { Tabs } from './Tabs.tsx';
import { TradePlanPanel } from './TradePlanPanel.tsx';

const TABS = [
  ['plan', 'Plan'],
  ['history', 'History'],
] as const;

/** The Trade plan tab: the drawing's plan (P3 T1) and its setup's own history (DT1, ADR 0121). */
export function TradePlanTabs() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('plan');
  return (
    <>
      <Tabs id="trade-plan" label="Trade plan views" tabs={TABS} value={tab} onChange={setTab} />
      <div {...tabPanel('trade-plan', tab)}>
        {tab === 'plan' ? <TradePlanPanel /> : <SetupHistoryPanel />}
      </div>
    </>
  );
}
