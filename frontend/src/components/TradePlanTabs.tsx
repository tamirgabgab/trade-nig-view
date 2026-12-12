import { useState } from 'react';

import { useUiStore } from '../store/uiStore.ts';

import { JournalPanel } from './JournalPanel.tsx';
import { OddsPanel } from './OddsPanel.tsx';
import { SetupHistoryPanel } from './SetupHistoryPanel.tsx';
import { SizeCheckPanel } from './SizeCheckPanel.tsx';
import { Tabs } from './Tabs.tsx';
import { TradePlanPanel } from './TradePlanPanel.tsx';

const TABS = [
  ['plan', 'Plan'],
  ['history', 'History'],
  ['size', 'Size & check'],
  ['odds', 'Odds'],
  ['journal', 'Journal'],
] as const;

/** The Trade plan tab: the drawing's plan (P3 T1), its setup's own history (DT1, ADR 0122), its
 *  size and pre-trade check (DT4, DT5, ADR 0126, mounted once opened), its odds (DT11, ADR 0130)
 *  and the decision journal of every symbol (DT13, ADR 0133, mounted once opened); they stay
 *  mounted, so a Run's result survives a look at the plan. */
export function TradePlanTabs() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('plan');
  // Size & check asks the server for a fresh price: only once it has been opened.
  const [sized, setSized] = useState(false);
  if (tab === 'size' && !sized) setSized(true);
  // The journal joins outcomes from the bars: only once it has been opened.
  const [read, setRead] = useState(false);
  if (tab === 'journal' && !read) setRead(true);
  // A journal marker's click on the chart (LP2): the Journal tab, on its decision.
  const go = useUiStore((s) => s.rowGo);
  const [took, setTook] = useState(0);
  if (go?.place === 'journal' && go.seq !== took) {
    setTook(go.seq);
    setTab('journal');
  }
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
          {each === 'plan' ? (
            <TradePlanPanel />
          ) : each === 'history' ? (
            <SetupHistoryPanel />
          ) : each === 'odds' ? (
            <OddsPanel />
          ) : each === 'journal' ? (
            read && <JournalPanel />
          ) : (
            sized && <SizeCheckPanel />
          )}
        </div>
      ))}
    </>
  );
}
