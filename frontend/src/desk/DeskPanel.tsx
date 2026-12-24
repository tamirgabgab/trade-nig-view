import { Ban, Check, CircleDashed, Clock, RefreshCw } from 'lucide-react';
import { useState } from 'react';

import { Badge, type BadgeTone } from '../components/Badge.tsx';
import panel from '../components/ForecastPanel.module.css';
import { format } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { symbolName } from '../components/symbolName.ts';
import styles from './DeskPanel.module.css';
import { deskSteps, STATE_WORDS, type StepId, type StepState } from './deskSteps.ts';
import { DeskStepBody } from './DeskStepBody.tsx';
import { useDeskFacts } from './useDeskFacts.ts';

/** A state's mark beside its word: the list reads at a glance, and not by colour alone. */
const MARKS: Record<StepState, readonly [typeof Check, BadgeTone]> = {
  done: [Check, 'neutral'],
  waiting: [Clock, 'neutral'],
  missing: [CircleDashed, 'warning'],
  plan: [Clock, 'neutral'],
  blocked: [Ban, 'warning'],
  stale: [RefreshCw, 'warning'],
};

/**
 * The Desk tab (DT14, ADR 0135): one trade on the charted symbol and its Trade plan drawing,
 * walked in the pack's order from the scan to the journal. Each step is a part that already
 * exists, shown with its state (done, waiting, missing, waits for the plan, blocked, stale) and why; it opens to
 * that part's own component. The order guides and does not gate: a step passed over is marked
 * Skipped. Paper only: the walk ends at today's entries and the journal, never at a broker.
 */
export function DeskPanel() {
  const desk = useDeskFacts();
  const steps = deskSteps(desk.facts);
  const [open, setOpen] = useState<StepId | null>(null);
  const done = steps.filter((s) => s.state === 'done').length;
  return (
    <div className={panel.panel}>
      <p className={`${panel.summary} ${panel.section}`}>
        {symbolName(desk.facts.symbol)}: {format(done, 'count')} of {format(steps.length, 'count')}{' '}
        steps done.
        {desk.facts.replay &&
          ' Bar Replay: read only, nothing is recorded or added; a replay shows the past, not a prediction.'}
      </p>
      <ol className={styles.steps} aria-label="Desk steps">
        {steps.map((s) => {
          const [Mark, tone] = MARKS[s.state];
          return (
            <li key={s.id} className={styles.step} data-state={s.state}>
              <h3 className={styles.head}>
                <button
                  type="button"
                  className={styles.toggle}
                  aria-expanded={open === s.id}
                  aria-controls={`desk-step-${s.id}`}
                  onClick={() => {
                    setOpen(open === s.id ? null : s.id);
                  }}
                >
                  <span className={styles.title}>{s.title}</span>
                  <Badge tone={tone} className={styles.state}>
                    <Mark size={12} aria-hidden />
                    {STATE_WORDS[s.state]}
                  </Badge>
                  {s.skipped && <Badge>Skipped</Badge>}
                </button>
              </h3>
              <p className={styles.reason}>{/[.!?]$/.test(s.reason) ? s.reason : `${s.reason}.`}</p>
              {open === s.id && (
                <div
                  id={`desk-step-${s.id}`}
                  className={styles.body}
                  role="group"
                  aria-label={s.title}
                >
                  <DeskStepBody id={s.id} desk={desk} />
                </div>
              )}
            </li>
          );
        })}
      </ol>
      <p className={`${panel.note} ${panel.section}`}>
        The order is a guide, not a gate (
        <LearnLink target="day-trade-desk">how the desk works</LearnLink>). Paper only: ChartLab
        sends no order, and the desk ends at today’s entries and the journal. A step that matched a
        rule is not a buy; a stop is a plan, not a guarantee. Not investment advice.
      </p>
    </div>
  );
}
