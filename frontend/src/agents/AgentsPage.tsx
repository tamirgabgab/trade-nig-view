import { useEffect, useState } from 'react';

import { PROFILE_IDS, useStrategyCatalog } from '../api/strategies.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { PageHeader } from '../components/PageHeader.tsx';
import settings from '../components/SettingsDialog.module.css';
import planner from '../planner/Planner.module.css';
import research from '../research/Research.module.css';
import { Accounts } from './Accounts.tsx';
import { PaperAgents } from './PaperAgents.tsx';
import { Recommendations } from './Recommendations.tsx';
import { Reviews } from './Reviews.tsx';

const TABS = [
  ['recommendations', 'Recommendations'],
  ['accounts', 'Accounts'],
  ['paper', 'Paper agents'],
  ['reviews', 'Reviews'],
] as const;
type Tab = (typeof TABS)[number][0];
/** Each tab's section of the user guide, for the `?`. */
const GUIDE = {
  recommendations: 'guide-agents#recommendations',
  accounts: 'guide-agents#accounts',
  paper: 'guide-agents#paper-agents',
  reviews: 'guide-agents#reviews',
} as const;

/**
 * The Agents view (AG1b, ADR 0089): each profile's recommendations as order tickets, its live
 * account in shekels (AG2, ADR 0090), the paper agents (AG0) and Claude's reviews (AG7). Paper only (CLAUDE.md §10):
 * nothing here sends an order anywhere.
 */
export function AgentsPage({ className }: { className: string | undefined }) {
  const [tab, setTab] = useState<Tab>('recommendations');
  const go = useUiStore((s) => s.agentsGo);
  const shown = useUiStore((s) => s.view === 'agents');
  const saved = useStrategyCatalog().data?.saved;
  // A way here from a model (UX6): its tab, which takes the model.
  const [went, setWent] = useState<number | null>(null);
  // Off while a model led here (its profile is the one asked for), on again once Agents is left.
  const [auto, setAuto] = useState(true);
  if (go !== null && go.seq !== went) {
    setWent(go.seq);
    setTab(go.tab);
    setAuto(false);
  }
  if (!shown && !auto) setAuto(true);
  // Opened on a profile with no saved model: the newest model's profile instead (UX6).
  useEffect(() => {
    if (!shown || !auto || saved === undefined) return;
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
        }
        guide={GUIDE[tab]}
      />
      <div role="tabpanel" aria-labelledby={`agents-tab-${tab}`} className={research.panel}>
        {tab === 'recommendations' && <Recommendations />}
        {tab === 'accounts' && <Accounts />}
        {tab === 'paper' && <PaperAgents />}
        {tab === 'reviews' && <Reviews />}
      </div>
    </section>
  );
}
