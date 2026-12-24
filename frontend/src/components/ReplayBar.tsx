import { ChevronLast, Flag, Pause, Play, Shuffle, StepForward, X } from 'lucide-react';
import { useMemo } from 'react';

import type { Bar } from '../api/bars.ts';
import { useFindStore } from '../store/findStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { REPLAY_SPEEDS, useReplayStore, type ReplaySpeed } from '../store/replayStore.ts';
import { dayEnds } from './calendar.ts';
import { DatePicker } from './DatePicker.tsx';
import { formatBarTime, localDate } from './formatClock.ts';
import { IconButton } from './IconButton.tsx';
import { PracticeControls } from './PracticeControls.tsx';
import styles from './ReplayBar.module.css';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

const ICON = 18;
/** A random start leaves room for warm-up before it and for the replay after it. */
const RANDOM_MARGIN = 50;

/**
 * Replay controls (R7), floating at the bottom of the chart. Picking: choose the start bar by a
 * click on the chart, a day in the calendar (only days with bars), the last bar or at random.
 * Replaying: play/pause, step (Shift+→), speed, the cursor's date, practice by hand (B6), exit (back
 * to the present).
 */
export function ReplayBar({
  bars,
  cursorIndex,
  onStep,
}: {
  bars: readonly Bar[];
  cursorIndex: number;
  onStep: () => void;
}) {
  const replay = useReplayStore();
  // A practice only moves forward: no jump to another bar while it runs (B6).
  const finding = useFindStore((s) => s.open);
  const practising = usePracticeStore((s) => s.session !== null);
  const zone = useDisplayTimeZone();
  // Each day with bars, as the chart shows it, and the index of its last bar (in date order).
  const ends = useMemo(() => dayEnds(bars, zone), [bars, zone]);
  const days = useMemo(() => [...ends.keys()], [ends]);
  const cursor = bars[cursorIndex];
  const startAt = (index: number) => {
    const bar = bars[Math.min(Math.max(index, 0), bars.length - 1)];
    if (bar !== undefined) replay.setCursor(bar.time, true);
  };

  return (
    <div className={styles.bar} role="toolbar" aria-label="Bar replay">
      {replay.mode === 'picking' ? (
        <span className={styles.hint}>Click a bar to start the replay there, or</span>
      ) : (
        <>
          <IconButton
            label={replay.playing ? 'Pause' : 'Play'}
            icon={replay.playing ? <Pause size={ICON} /> : <Play size={ICON} />}
            pressed={replay.playing}
            tooltipSide="top"
            onClick={() => {
              replay.setPlaying(!replay.playing);
            }}
          />
          <IconButton
            label="Next bar"
            shortcut="Shift+→"
            icon={<StepForward size={ICON} />}
            tooltipSide="top"
            onClick={onStep}
          />
          <select
            className={styles.speed}
            aria-label="Replay speed"
            value={replay.speed}
            onChange={(event) => {
              replay.setSpeed(Number(event.target.value) as ReplaySpeed);
            }}
          >
            {REPLAY_SPEEDS.map((speed) => (
              <option key={speed} value={speed}>
                {speed} bar/s
              </option>
            ))}
          </select>
          <span className={styles.cursor} aria-live="off">
            {cursor === undefined ? '—' : formatBarTime(cursor.time, zone)}
          </span>
          <IconButton
            label="Run until a condition"
            tooltip="Run until a condition becomes true"
            icon={<Flag size={ICON} />}
            pressed={finding}
            tooltipSide="top"
            onClick={() => {
              const { close, show } = useFindStore.getState();
              if (finding) close();
              else show();
            }}
          />
          <span className={styles.separator} aria-hidden="true" />
          <PracticeControls />
          <span className={styles.separator} aria-hidden="true" />
        </>
      )}
      {!practising && (
        <>
          <DatePicker
            label="Start date"
            days={days}
            value={cursor === undefined ? undefined : localDate(cursor.time, zone)}
            onPick={(day) => {
              const index = ends.get(day);
              if (index !== undefined) startAt(index);
            }}
          />
          <IconButton
            label="Go to the last bar"
            icon={<ChevronLast size={ICON} />}
            tooltipSide="top"
            onClick={() => {
              startAt(bars.length - 1);
            }}
          />
          <IconButton
            label="Start at a random bar"
            icon={<Shuffle size={ICON} />}
            tooltipSide="top"
            onClick={() => {
              const span = Math.max(bars.length - 2 * RANDOM_MARGIN, 1);
              startAt(Math.min(RANDOM_MARGIN, bars.length - 1) + Math.floor(Math.random() * span));
            }}
          />
        </>
      )}
      <span className={styles.separator} aria-hidden="true" />
      <IconButton
        label="Exit replay"
        icon={<X size={ICON} />}
        tooltipSide="top"
        onClick={replay.exit}
      />
    </div>
  );
}
