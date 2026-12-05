import { useState } from 'react';

import type { Basis } from '../api/sectors.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import settings from '../components/SettingsDialog.module.css';
import planner from '../planner/Planner.module.css';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { BreadthTab } from './BreadthTab.tsx';
import { CorrelationTab } from './CorrelationTab.tsx';
import { RelativeStrength } from './RelativeStrength.tsx';
import styles from './Research.module.css';
import { RotationTab } from './RotationTab.tsx';
import { SectorMap } from './SectorMap.tsx';
import { SectorReturns } from './SectorReturns.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';

const TABS = [
  ['returns', 'Returns'],
  ['map', 'Map'],
  ['strength', 'Relative strength'],
  ['correlation', 'Correlation'],
  ['rotation', 'Rotation'],
  ['breadth', 'Breadth'],
] as const;
type Tab = (typeof TABS)[number][0];
/** Each tab's section of the user guide, for the `?`. */
const GUIDE: Record<Tab, string> = {
  returns: 'guide-research#returns',
  map: 'guide-research#map',
  strength: 'guide-research#relative-strength',
  correlation: 'guide-research#correlation',
  rotation: 'guide-research#rotation',
  breadth: 'guide-research#breadth',
};
const BASES: [Basis, string][] = [
  ['total', 'Total return'],
  ['price', 'Price return'],
];

/**
 * The research pages (E2 and E3, ADR 0067 and 0068; the map, G4): the sectors of the universe,
 * their returns, a map of their members, relative strength, correlation, rotation and breadth. The chart stays mounted under the page; a
 * symbol's name charts it.
 */
export function ResearchPage({ className }: { className: string | undefined }) {
  const [tab, setTab] = useState<Tab>('returns');
  // Opened on a tab from elsewhere (UX6: a sector's link from Markets opens Returns).
  const go = useUiStore((s) => s.pageGo);
  const [took, setTook] = useState(0);
  if (go !== null && go.view === 'research' && go.seq !== took) {
    setTook(go.seq);
    const id = TABS.find(([each]) => each === go.tab)?.[0];
    if (id !== undefined) setTab(id);
  }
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
          <div className={settings.tabs} role="tablist" aria-label="Sector research">
            {TABS.map(([id, name]) => (
              <button
                key={id}
                type="button"
                role="tab"
                id={`research-tab-${id}`}
                aria-selected={tab === id}
                className={settings.tab}
                onClick={() => {
                  setTab(id);
                }}
              >
                {name}
              </button>
            ))}
          </div>
        }
        guide={GUIDE[tab]}
      />
      {/* Breadth reads closes whatever the basis: no switch there. */}
      {tab !== 'breadth' && (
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
      <div role="tabpanel" aria-labelledby={`research-tab-${tab}`} className={styles.panel}>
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
      </div>
    </section>
  );
}
