import { useState } from 'react';

import type { Basis } from '../api/sectors.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import planner from '../planner/Planner.module.css';
import { PAGE_TABS, usePageTab, type PageTab } from '../routes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { BreadthTab } from './BreadthTab.tsx';
import { CorrelationTab } from './CorrelationTab.tsx';
import { EtfLabTab } from './EtfLabTab.tsx';
import { AgentTab } from './AgentTab.tsx';
import { EventsTab } from './EventsTab.tsx';
import { PortfolioTab } from './PortfolioTab.tsx';
import { RelationsTab } from './RelationsTab.tsx';
import { ResidualsTab } from './ResidualsTab.tsx';
import { RelativeStrength } from './RelativeStrength.tsx';
import styles from './Research.module.css';
import { RotationTab } from './RotationTab.tsx';
import { SectorMap } from './SectorMap.tsx';
import { SectorReturns } from './SectorReturns.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { UniverseTab } from './UniverseTab.tsx';

type Tab = PageTab<'research'>;
/** Each tab's section of the user guide, for the `?`. */
/** The names the tabs' groups open with (FL1, ADR 0245). */
const GROUPS = { residuals: 'Quant', events: 'Studies' };

const GUIDE: Record<Tab, string> = {
  returns: 'guide-research#returns',
  map: 'guide-research#map',
  strength: 'guide-research#relative-strength',
  correlation: 'guide-research#correlation',
  rotation: 'guide-research#rotation',
  breadth: 'guide-research#breadth',
  residuals: 'guide-research#residuals',
  portfolio: 'guide-research#portfolio',
  etfs: 'guide-research#etf-lab',
  relations: 'guide-research#relations',
  universe: 'guide-research#universe',
  events: 'guide-research#events',
  agent: 'guide-research#agent',
};
const BASES: [Basis, string][] = [
  ['total', 'Total return'],
  ['price', 'Price return'],
];

/**
 * The research pages (E2 and E3, ADR 0067 and 0068; the map, G4): the sectors of the universe,
 * their returns, a map of their members, relative strength, correlation, rotation and breadth;
 * residuals (QB1), optimal weights (QB2a), the ETF lab (QB2b), the relationships lab (QB5) and the
 * research universe (QB4); event studies (NT5). The chart stays mounted under the page; a
 * symbol's name charts it.
 */
export function ResearchPage({ className }: { className: string | undefined }) {
  const tab = usePageTab('research');
  const setTab = (id: Tab) => {
    useUiStore.getState().setPageTab('research', id);
  };
  const [basis, setBasis] = useState<Basis>('total');
  const [symbol, setSymbol] = useState<string | null>(null);
  // "See the sectors by their ETFs": the rotation map on its default set, started again.
  const [rotationKey, setRotationKey] = useState(0);
  const toEtfs = () => {
    setRotationKey((k) => k + 1);
    setTab('rotation');
  };
  const chart = (picked: string) => {
    useChartStore.getState().setSymbol(picked);
    useUiStore.getState().setView('chart');
  };
  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Sectors">
      <PageHeader
        title="Sectors"
        tabs={
          <Tabs
            id="research"
            label="Sector research"
            tabs={PAGE_TABS.research}
            groups={GROUPS}
            value={tab}
            onChange={setTab}
          />
        }
        guide={GUIDE[tab]}
      />
      {/* Breadth reads closes, Residuals, Portfolio and the ETF lab adjusted closes whatever the
          basis, and the Universe and Events tabs have no returns basis: no switch there. */}
      {![
        'breadth',
        'residuals',
        'portfolio',
        'etfs',
        'relations',
        'universe',
        'events',
        'agent',
      ].includes(tab) && (
        <div className={styles.bar}>
          <SegmentedControl
            label="Returns"
            options={BASES.map(([value, label]) => ({ value, label }))}
            value={basis}
            onChange={setBasis}
          />
        </div>
      )}
      {/* One tab at a time: what it asked for stays cached while another one is looked at. */}
      <div {...tabPanel('research', tab)} className={styles.panel}>
        {tab === 'returns' && (
          <div className={styles.page}>
            <SectorReturns
              basis={basis}
              onChart={chart}
              onStrength={(picked) => {
                setSymbol(picked);
                setTab('strength');
              }}
            />
          </div>
        )}
        {tab === 'map' && (
          <div className={styles.page}>
            <SectorMap basis={basis} onChart={chart} onEtfs={toEtfs} />
          </div>
        )}
        {tab === 'strength' && (
          <RelativeStrength basis={basis} symbol={symbol} onSymbol={setSymbol} />
        )}
        {tab === 'correlation' && <CorrelationTab basis={basis} onEtfs={toEtfs} />}
        {tab === 'rotation' && <RotationTab key={rotationKey} basis={basis} onEtfs={toEtfs} />}
        {tab === 'breadth' && <BreadthTab onEtfs={toEtfs} />}
        {tab === 'residuals' && <ResidualsTab onEtfs={toEtfs} />}
        {tab === 'portfolio' && <PortfolioTab onEtfs={toEtfs} />}
        {tab === 'etfs' && <EtfLabTab />}
        {tab === 'relations' && <RelationsTab />}
        {tab === 'universe' && <UniverseTab />}
        {tab === 'events' && <EventsTab />}
        {tab === 'agent' && <AgentTab />}
      </div>
    </section>
  );
}
