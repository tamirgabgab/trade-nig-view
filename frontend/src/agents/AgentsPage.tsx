import { useState } from 'react';

import settings from '../components/SettingsDialog.module.css';
import planner from '../planner/Planner.module.css';
import research from '../research/Research.module.css';
import { Accounts } from './Accounts.tsx';
import { PaperAgents } from './PaperAgents.tsx';
import { Recommendations } from './Recommendations.tsx';

const TABS = [
  ['recommendations', 'Recommendations'],
  ['accounts', 'Accounts'],
  ['paper', 'Paper agents'],
] as const;
type Tab = (typeof TABS)[number][0];

/**
 * The Agents view (AG1b, ADR 0089): each profile's recommendations as order tickets, its live
 * account in shekels (AG2, ADR 0090), and the paper agents (AG0). Paper only (CLAUDE.md §10):
 * nothing here sends an order anywhere.
 */
export function AgentsPage({ className }: { className: string | undefined }) {
  const [tab, setTab] = useState<Tab>('recommendations');
  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Agents">
      <div className={settings.tabs} role="tablist" aria-label="Agent pages">
        {TABS.map(([id, name]) => (
          <button
            key={id}
            type="button"
            role="tab"
            id={`agents-tab-${id}`}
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
      <div role="tabpanel" aria-labelledby={`agents-tab-${tab}`} className={research.panel}>
        {tab === 'recommendations' && <Recommendations />}
        {tab === 'accounts' && <Accounts />}
        {tab === 'paper' && <PaperAgents />}
      </div>
    </section>
  );
}
