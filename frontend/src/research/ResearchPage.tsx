import { useState } from 'react';

import type { Basis } from '../api/sectors.ts';
import settings from '../components/SettingsDialog.module.css';
import planner from '../planner/Planner.module.css';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { RelativeStrength } from './RelativeStrength.tsx';
import styles from './Research.module.css';
import { SectorReturns } from './SectorReturns.tsx';

const TABS = [
  ['returns', 'Returns'],
  ['strength', 'Relative strength'],
] as const;
type Tab = (typeof TABS)[number][0];
const BASES: [Basis, string][] = [
  ['total', 'Total return'],
  ['price', 'Price return'],
];

/**
 * The research pages (E2, ADR 0067): the sectors of the universe, their returns and their
 * relative strength. The chart stays mounted under the page; a symbol's name charts it.
 */
export function ResearchPage({ className }: { className: string | undefined }) {
  const [tab, setTab] = useState<Tab>('returns');
  const [basis, setBasis] = useState<Basis>('total');
  const [symbol, setSymbol] = useState<string | null>(null);
  const chart = (picked: string) => {
    useChartStore.getState().setSymbol(picked);
    useUiStore.getState().setView('chart');
  };
  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Research">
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
      <div className={styles.bar}>
        <div className={styles.group} role="group" aria-label="Returns">
          {BASES.map(([id, name]) => (
            <button
              key={id}
              type="button"
              className={styles.choice}
              aria-pressed={basis === id}
              onClick={() => {
                setBasis(id);
              }}
            >
              {name}
            </button>
          ))}
        </div>
      </div>
      {/* One tab at a time: what it asked for stays cached while another one is looked at. */}
      <div role="tabpanel" aria-labelledby={`research-tab-${tab}`} className={styles.panel}>
        {tab === 'returns' ? (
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
        ) : (
          <RelativeStrength basis={basis} symbol={symbol} onSymbol={setSymbol} />
        )}
      </div>
    </section>
  );
}
