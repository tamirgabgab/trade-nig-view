import { ChevronDown, ChevronUp, GripHorizontal, X } from 'lucide-react';
import { useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react';

import { useDemoDay, useDemoDayRun, useDemoSteps } from '../api/demo.ts';
import { useMarks, useSaveMark } from '../api/marks.ts';
import { Button } from '../components/Button.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { format } from '../components/formatNumber.ts';
import { GuideButton } from '../components/GuideButton.tsx';
import { IconButton } from '../components/IconButton.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { Failed } from '../portfolio/Failed.tsx';
import { SHOWN, useDemoStore, type Shown } from '../store/demoStore.ts';
import styles from './Demo.module.css';
import { DemoReport } from './DemoReport.tsx';
import { DemoStepRow } from './DemoStepRow.tsx';
import { Phase } from './Phase.tsx';
import { daySummary, groupsOf, isMarked, SHOWN_NAMES, stepsOf, type Marks } from './demoView.ts';

const STEP = 24;
const ARROWS: Record<string, readonly [number, number]> = {
  ArrowLeft: [-STEP, 0],
  ArrowRight: [STEP, 0],
  ArrowUp: [0, -STEP],
  ArrowDown: [0, STEP],
};
const NONE: Marks = new Map();

/**
 * The demo centre (DC1, ADR 0276): the pending demo's steps in a window that floats over every
 * view, so a step is read beside the screen it is about. It is not a dialog: nothing under it is
 * blocked, and Esc and a click outside leave it. Moved by its title bar, or by the arrow keys on
 * its handle; folded to that bar; as it was left after a reload.
 */
export function DemoWindow() {
  const { small, left, top, shown, hideMarked } = useDemoStore();
  const [report, setReport] = useState(false);
  const steps = useDemoSteps();
  const read = useMarks();
  const { save, error: unsaved } = useSaveMark();
  const day = useDemoDay().data;
  const run = useDemoDayRun();
  const box = useRef<HTMLElement>(null);
  const grip = useRef<readonly [number, number] | null>(null);

  const marks = read.data ?? NONE;
  const all = steps.data ?? [];
  const listed = stepsOf(all, shown);
  const done = listed.filter((s) => isMarked(marks, s)).length;
  const verdicts = new Map(day?.lines.map((x) => [x.step, x]));

  const moveTo = (x: number, y: number) => {
    useDemoStore.setState({ left: Math.max(x, 0), top: Math.max(y, 0) });
  };
  /** Where it is on screen: CSS may keep it nearer than where it was put. */
  const corner = () => box.current?.getBoundingClientRect() ?? new DOMRect(left, top);
  const drag = {
    onPointerDown: (event: PointerEvent<HTMLElement>) => {
      if (event.button !== 0 || (event.target as Element).closest('button:not([data-grip])'))
        return;
      const at = corner();
      grip.current = [event.clientX - at.left, event.clientY - at.top];
      event.currentTarget.setPointerCapture(event.pointerId);
    },
    onPointerMove: (event: PointerEvent<HTMLElement>) => {
      if (grip.current === null) return;
      moveTo(event.clientX - grip.current[0], event.clientY - grip.current[1]);
    },
    onLostPointerCapture: () => {
      grip.current = null;
    },
  };
  return (
    <section
      ref={box}
      className={styles.window}
      aria-label="Demo steps"
      data-small={small ? '' : undefined}
      style={{ '--left': `${String(left)}px`, '--top': `${String(top)}px` } as CSSProperties}
    >
      <header className={styles.bar} {...drag}>
        <IconButton
          label="Move the window"
          tooltip="Drag the bar, or use the arrow keys here"
          icon={<GripHorizontal size={16} />}
          tooltipSide="bottom"
          data-grip=""
          onKeyDown={(event: KeyboardEvent) => {
            const by = ARROWS[event.key];
            if (by === undefined) return;
            event.preventDefault();
            const at = corner();
            moveTo(at.left + by[0], at.top + by[1]);
          }}
        />
        <h2 className={styles.title}>Demo steps</h2>
        <span className={styles.count}>
          {format(done, 'count')} of {format(listed.length, 'count')} marked
        </span>
        <GuideButton section="guide-getting-started#the-demo-steps" />
        <IconButton
          label={small ? 'Unfold the window' : 'Fold the window'}
          icon={small ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
          tooltipSide="bottom-end"
          aria-expanded={!small}
          onClick={() => {
            useDemoStore.setState({ small: !small });
          }}
        />
        <IconButton
          label="Close"
          icon={<X size={16} />}
          tooltipSide="bottom-end"
          onClick={() => {
            useDemoStore.setState({ open: false });
          }}
        />
      </header>
      {!small && (
        <>
          <div className={styles.tools}>
            {report ? (
              <Button
                size="sm"
                onClick={() => {
                  setReport(false);
                }}
              >
                Back to the steps
              </Button>
            ) : (
              <>
                <select
                  className={styles.select}
                  aria-label="Which steps"
                  value={shown}
                  onChange={(event) => {
                    useDemoStore.setState({ shown: event.target.value as Shown });
                  }}
                >
                  {SHOWN.map((s) => (
                    <option key={s} value={s}>
                      {SHOWN_NAMES[s]} ({format(stepsOf(all, s).length, 'count')})
                    </option>
                  ))}
                </select>
                <label className={styles.check}>
                  <input
                    type="checkbox"
                    checked={hideMarked}
                    onChange={(event) => {
                      useDemoStore.setState({ hideMarked: event.target.checked });
                    }}
                  />
                  Hide the marked
                </label>
                <Button
                  size="sm"
                  onClick={() => {
                    setReport(true);
                  }}
                >
                  Report
                </Button>
              </>
            )}
            <Button
              size="sm"
              disabled={day === undefined || run.isPending}
              title="Checks the steps that need your real data. It writes nothing of yours, and its reasons hold no amount, holding or key"
              onClick={() => {
                run.mutate(day?.running ? 'DELETE' : 'POST');
              }}
            >
              {day?.running ? 'Stop the demo day' : 'Run the demo day'}
            </Button>
          </div>
          <Failed error={steps.error ?? read.error ?? unsaved ?? run.error} />
          {day !== undefined && (day.running || day.at !== null || day.failed) && (
            <p className={styles.hint} role="status">
              {day.failed ? (
                'The demo day ended with no report: the window ChartLab runs in says why.'
              ) : day.running ? (
                `Demo day: ${format(day.lines.length, 'count')}${day.total === null ? '' : ` of ${format(day.total, 'count')}`} checks done…`
              ) : (
                <>
                  Demo day: {daySummary(day)}
                  {day.total !== null &&
                    day.lines.length < day.total &&
                    `, stopped after ${format(day.lines.length, 'count')} of ${format(day.total, 'count')} checks`}
                  {day.at !== null && (
                    <>
                      , <EventTime time={day.at} />
                    </>
                  )}
                </>
              )}
            </p>
          )}
          <div className={styles.body}>
            {steps.data === undefined && steps.error === null ? (
              <Skeleton label="Reading the steps…" />
            ) : report ? (
              <DemoReport steps={all} marks={marks} day={day} />
            ) : listed.length === 0 ? (
              <p className={styles.hint}>No open step of this kind.</p>
            ) : (
              groupsOf(listed).map(({ name, steps: of }) => (
                <Phase
                  key={`${shown} ${name}`}
                  name={name}
                  done={of.filter((s) => isMarked(marks, s)).length}
                  total={of.length}
                >
                  {of
                    .filter((s) => !hideMarked || !isMarked(marks, s))
                    .map((s) => (
                      <DemoStepRow
                        key={s.id}
                        step={s}
                        mark={marks.get(s.id)}
                        verdict={verdicts.get(s.id)}
                        onMark={
                          read.data &&
                          ((change) => {
                            save(s.id, change);
                          })
                        }
                      />
                    ))}
                </Phase>
              ))
            )}
          </div>
        </>
      )}
    </section>
  );
}
