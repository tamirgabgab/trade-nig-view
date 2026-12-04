import type { JobProgress } from '../api/jobs.ts';
import panel from '../components/IndicatorSettingsPanel.module.css';
import styles from './Planner.module.css';

interface PlannerProgressProps {
  /** What runs, for the bar's name: "Simulate", say. */
  label: string;
  /** Null until the run first reports. */
  progress: JobProgress | null;
  onCancel: () => void;
}

/** A long run's share done, the time left once it can be estimated, and a way to stop it. */
export function PlannerProgress({ label, progress, onCancel }: PlannerProgressProps) {
  const done = Math.floor(progress?.donePct ?? 0);
  const left = progress?.leftSeconds ?? null;
  return (
    <p className={styles.progress} role="status">
      <progress max={100} value={done} aria-label={`${label} progress`} />
      <span>
        {done}%
        {left === null
          ? ' · starting…'
          : ` · about ${String(Math.max(1, Math.round(left)))} s left`}
      </span>
      <button type="button" className={panel.secondary} onClick={onCancel}>
        Cancel
      </button>
    </p>
  );
}
