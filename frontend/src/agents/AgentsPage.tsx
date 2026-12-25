import { useEffect, useRef, useState } from 'react';

import { PROFILE_IDS, useStrategyCatalog } from '../api/strategies.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import { tabPanel } from '../components/tabPanel.ts';
import { Tabs } from '../components/Tabs.tsx';
import { PAGE_TABS, takeLinkedProfile, usePageTab } from '../routes.ts';
import planner from '../planner/Planner.module.css';
import research from '../research/Research.module.css';
import { AgentTab } from '../research/AgentTab.tsx';
import { Accounts } from './Accounts.tsx';
import { AgentsHome } from './AgentsHome.tsx';
import { PaperAgents } from './PaperAgents.tsx';
import { Ranking } from './Ranking.tsx';
import { Recommendations } from './Recommendations.tsx';
import { Reviews } from './Reviews.tsx';

/** Each tab's section of the user guide, for the `?`. */
const GUIDE = {
  home: 'guide-agents#home',
  recommendations: 'guide-agents#recommendations',
  ranking: 'guide-agents#ranking',
  accounts: 'guide-agents#accounts',
  research: 'guide-agents#research-agent',
  paper: 'guide-agents#paper-agents',
  reviews: 'guide-agents#reviews',
} as const;

/**
 * The Agents view (AG1b, ADR 0089): its Home (BT5, ADR 0268), each profile's recommendations as
 * order tickets, its live account in shekels (AG2, ADR 0090), the ranking across stocks (QB8, ADR
 * 0155), the research agent (NT7, ADR 0170), the paper agents (AG0) and Claude's reviews (AG7).
 * Paper only (CLAUDE.md §10): nothing here sends an order anywhere.
 */
export function AgentsPage({ className }: { className: string | undefined }) {
  const tab = usePageTab('agents');
  const go = useUiStore((s) => s.agentsGo);
  const shown = useUiStore((s) => s.view === 'agents');
  const saved = useStrategyCatalog().data?.saved;
  // A way here from a model (UX6): its tab, which takes the model.
  const [went, setWent] = useState<number | null>(null);
  // Off while a model led here (its profile is the one asked for), on again once Agents is left.
  const [auto, setAuto] = useState(true);
  if (go !== null && go.seq !== went) {
    setWent(go.seq);
    setAuto(false);
  }
  if (!shown && !auto) setAuto(true);
  // An address that names the profile keeps it (UX9) until Agents is left.
  const linked = useRef(false);
  // Opened on a profile with no saved model: the newest model's profile instead (UX6).
  useEffect(() => {
    const took = takeLinkedProfile();
    if (!shown) {
      linked.current = false;
      return;
    }
    if (took) linked.current = true;
    // Settings › General can turn the move off (DEF3).
    if (!useSettingsStore.getState().general.agentsNewest) return;
    if (!auto || linked.current || saved === undefined) return;
    const models = saved.filter((s) => s.model);
    const { profile, setProfile } = useProfileStore.getState();
    if (models.some((m) => m.profile === profile)) return;
    const newest = models.reduce<(typeof models)[number] | undefined>(
      (best, m) => (best === undefined || m.updatedAt > best.updatedAt ? m : best),
      undefined,
    );
    const id = PROFILE_IDS.find((p) => p === newest?.profile);
    if (id !== undefined) setProfile(id);
  }, [shown, saved, auto]);
  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Agents">
      <PageHeader
        title="Agents"
        tabs={
          <Tabs
            id="agents"
            label="Agent pages"
            tabs={PAGE_TABS.agents}
            value={tab}
            onChange={(id) => {
              useUiStore.getState().setPageTab('agents', id);
            }}
          />
        }
        guide={GUIDE[tab]}
      />
      <div {...tabPanel('agents', tab)} className={research.panel}>
        {tab === 'home' && <AgentsHome />}
        {tab === 'recommendations' && <Recommendations />}
        {tab === 'ranking' && <Ranking />}
        {tab === 'accounts' && <Accounts />}
        {tab === 'research' && <AgentTab />}
        {tab === 'paper' && <PaperAgents />}
        {tab === 'reviews' && <Reviews />}
      </div>
    </section>
  );
}
