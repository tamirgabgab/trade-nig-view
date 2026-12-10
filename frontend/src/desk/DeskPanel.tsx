import { Ban, Check, CircleDashed, Clock, RefreshCw } from 'lucide-react';
import { useState } from 'react';

import type { Odds } from '../api/odds.ts';
import { useRunState } from '../api/useSharedRun.ts';
import { AlertMyPlan } from '../components/AlertMyPlan.tsx';
import { Badge, type BadgeTone } from '../components/Badge.tsx';
import { EarningsWarning } from '../components/EarningsWarning.tsx';
import { ExitRulesForm } from '../components/ExitRulesForm.tsx';
import panel from '../components/ForecastPanel.module.css';
import { format } from '../components/formatNumber.ts';
import { JournalPanel } from '../components/JournalPanel.tsx';
import { LearnLink } from '../components/LearnLink.tsx';
import { NewsPanel } from '../components/NewsPanel.tsx';
import { OddsPanel } from '../components/OddsPanel.tsx';
import { OddsWhy } from '../components/OddsWhy.tsx';
import { RecordDecision } from '../components/RecordDecision.tsx';
import { ScanPanel } from '../components/ScanPanel.tsx';
import { SetupHistoryPanel } from '../components/SetupHistoryPanel.tsx';
import { SizeCheckView } from '../components/SizeCheckPanel.tsx';
import { TradePlanPanel } from '../components/TradePlanPanel.tsx';
import { useDrawnPlan } from '../components/useDrawnPlan.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import styles from './DeskPanel.module.css';
import {
  deskSteps,
  enteredBar,
  recordBar,
  STATE_WORDS,
  type StepId,
  type StepState,
} from './deskSteps.ts';
import { DeskTrigger } from './DeskTrigger.tsx';
import { useDeskFacts } from './useDeskFacts.ts';

/** A state's mark beside its word: the list reads at a glance, and not by colour alone. */
const MARKS: Record<StepState, readonly [typeof Check, BadgeTone]> = {
  done: [Check, 'neutral'],
  waiting: [Clock, 'neutral'],
  missing: [CircleDashed, 'warning'],
  blocked: [Ban, 'warning'],
  stale: [RefreshCw, 'warning'],
};

type Desk = ReturnType<typeof useDeskFacts>;

/** A step's own part: the component its tab shows, on the same hooks and stores. */
function StepBody({ id, desk }: { id: StepId; desk: Desk }) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const odds = useRunState<unknown, Odds>('odds').data;
  const { facts, size } = desk;
  const plan =
    drawn === undefined || entry === undefined || target === undefined || stop === undefined
      ? null
      : { drawn, entry, target, stop };
  const noPlan = <p className={panel.empty}>Draw a Trade plan first (the Trigger step).</p>;
  switch (id) {
    case 'scan':
      return <ScanPanel />;
    case 'news':
      return (
        <>
          <EarningsWarning />
          <NewsPanel />
        </>
      );
    case 'trigger':
      return <DeskTrigger row={desk.row} scan={desk.scan} replay={facts.replay} />;
    case 'exits':
      return plan === null ? (
        noPlan
      ) : (
        <ExitRulesForm
          {...plan}
          symbol={symbol}
          interval={interval}
          adjusted={adjusted}
          cursor={cursor}
          decimals={decimals}
        />
      );
    case 'history':
      return (
        <>
          <SetupHistoryPanel />
          {plan !== null && (
            <section aria-label="Session clock">
              <h4 className={panel.heading}>Session clock: the plan on the history’s paths</h4>
              <TradePlanPanel embedded />
            </section>
          )}
        </>
      );
    case 'odds':
      return <OddsPanel />;
    case 'size':
    case 'check':
      return <SizeCheckView size={size} part={id} />;
    case 'why':
      return (
        <>
          {/* A stale Odds Run feeds nothing: its card is not shown as this drawing's. */}
          {facts.odds !== 'fresh' ? (
            <p className={panel.empty}>
              The odds’ card needs an Odds Run on this drawing and this bar (the Odds step).
            </p>
          ) : (
            odds?.explain != null && <OddsWhy e={odds.explain} decimals={decimals} />
          )}
          <SizeCheckView size={size} part="why" />
        </>
      );
    case 'alerts':
      return plan === null ? (
        noPlan
      ) : (
        <section className={panel.section}>
          <AlertMyPlan
            symbol={symbol}
            entry={plan.entry}
            target={plan.target}
            stop={plan.stop}
            decimals={decimals}
          />
        </section>
      );
    case 'journal':
      return (
        <>
          {plan !== null && size.request !== null && size.sized.data !== undefined && (
            <RecordDecision
              drawingId={plan.drawn.id}
              request={size.request}
              h={h}
              replay={cursor !== null}
              stale={size.sized.isPlaceholderData}
              deskBar={recordBar(facts)}
              enteredBar={enteredBar(facts)}
            />
          )}
          <JournalPanel />
        </>
      );
  }
}

/**
 * The Desk tab (DT14, ADR 0135): one trade on the charted symbol and its Trade plan drawing,
 * walked in the pack's order from the scan to the journal. Each step is a part that already
 * exists, shown with its state (done, waiting, missing, blocked, stale) and why; it opens to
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
        {desk.facts.symbol}: {format(done, 'count')} of {format(steps.length, 'count')} steps done.
        {desk.facts.replay && ' Bar Replay: read only, nothing is recorded or added.'}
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
              <p className={styles.reason}>{s.reason}.</p>
              {open === s.id && (
                <div
                  id={`desk-step-${s.id}`}
                  className={styles.body}
                  role="group"
                  aria-label={s.title}
                >
                  <StepBody id={s.id} desk={desk} />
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
