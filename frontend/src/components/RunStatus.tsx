import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';

import { BACKFILL_KEY, fetchBackfill } from '../api/backfill.ts';
import { useLeaderboard, type ProfileId } from '../api/leaderboard.ts';
import { useProfiles } from '../api/strategies.ts';
import { useJobStore, type Run } from '../store/jobStore.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { showsTab, useUiStore, type SidebarTab } from '../store/uiStore.ts';
import { format } from './formatNumber.ts';
import styles from './RunStatus.module.css';

/** The chart's side panel shows `tab`: the run's screen is in view. */
function onSidebar(tab: SidebarTab): boolean {
  const ui = useUiStore.getState();
  return ui.view === 'chart' && showsTab(ui, tab);
}

/** Watch a run read from the backend: tracked while `active`, ended (with `done`) once not. */
function useTracked(run: Run, active: boolean, done: string | null) {
  const was = useRef(false);
  // After every render: its data changes only with the query's.
  useEffect(() => {
    const jobs = useJobStore.getState();
    if (active) jobs.track(run);
    else if (was.current) jobs.end(run.id, done);
    was.current = active;
  });
}

/**
 * A leaderboard run (B7), whichever profile runs: the current profile's board (one request when
 * nothing runs, every 1.5 s while any profile runs) says which profile runs, and that profile's
 * board is watched until its run ends.
 */
function LeaderboardRun() {
  const shared = useProfileStore((s) => s.profile);
  const running = useLeaderboard(shared).data?.running ?? null;
  const [profile, setProfile] = useState<ProfileId>(shared);
  if (running !== null && running !== profile) setProfile(running);
  const data = useLeaderboard(profile).data;
  const label = useProfiles().data?.find((p) => p.id === profile)?.label ?? profile;
  const run = data?.run;
  const active = data?.running === profile && run?.status === 'running';
  useTracked(
    {
      id: 'leaderboard',
      label: 'Leaderboard',
      pct: run && run.total > 0 ? (100 * run.done) / run.total : null,
      left: null,
      show: () => {
        useProfileStore.getState().setProfile(profile);
        useUiStore.getState().openSidebar('strategy');
        useUiStore.getState().setView('chart');
      },
      here: () => onSidebar('strategy'),
    },
    active,
    run?.status === 'done' ? `${label} leaderboard done` : null,
  );
  return null;
}

/** The backfill (its table is in Data quality): read once, then every 5 s while it downloads. */
function BackfillRun() {
  const status = useQuery({
    queryKey: BACKFILL_KEY,
    queryFn: fetchBackfill,
    // Switched on, it may be idle (nothing left): then it is read as Data quality reads it.
    refetchInterval: (q) => {
      const status = q.state.data;
      if (status?.running !== true) return false;
      return status.current !== null ? 5000 : 30_000;
    },
    refetchIntervalInBackground: true, // its end is told while the window is hidden (FL1)
  }).data;
  const active = status !== undefined && status.running && status.current !== null;
  useTracked(
    {
      id: 'backfill',
      label: 'Backfill',
      pct:
        status !== undefined && status.totalDays > 0
          ? (100 * status.doneDays) / status.totalDays
          : null,
      left: null,
      show: () => {
        useUiStore.getState().openSidebar('quality');
        useUiStore.getState().setView('chart');
      },
      here: () => onSidebar('quality'),
    },
    active,
    status?.running === true ? 'Backfill done: nothing is left to download' : null,
  );
  return null;
}

/**
 * The long runs in the top bar (UX6): a leaderboard, the Planner's runs and the backfill, each a
 * chip with its name and share done (the time left in its tooltip); a click goes to its screen.
 * `short`: in a narrow window its name is in its tooltip alone (WV2).
 */
export function RunStatus({ short }: { short: boolean }) {
  const runs = useJobStore((s) => s.runs);
  return (
    <>
      <LeaderboardRun />
      <BackfillRun />
      {runs.map((run) => {
        const pct = run.pct === null ? '' : ` ${format(Math.floor(run.pct), 'count')}%`;
        const left =
          run.left === null
            ? 'Running'
            : `About ${format(Math.max(1, Math.round(run.left)), 'count')} s left`;
        return (
          <button
            key={run.id}
            type="button"
            className={styles.chip}
            title={`${run.label}. ${left}: click to see it`}
            aria-label={`${run.label}${pct} done: show it`}
            onClick={run.show}
          >
            <span className={styles.spinner} aria-hidden="true" />
            <span className={short ? styles.name : undefined}>{run.label}</span>
            {pct}
          </button>
        );
      })}
    </>
  );
}
