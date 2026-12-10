import type { Odds } from '../api/odds.ts';
import { useRunState } from '../api/useSharedRun.ts';
import { AlertMyPlan } from '../components/AlertMyPlan.tsx';
import { EarningsWarning } from '../components/EarningsWarning.tsx';
import { ExitRulesForm } from '../components/ExitRulesForm.tsx';
import panel from '../components/ForecastPanel.module.css';
import { JournalPanel } from '../components/JournalPanel.tsx';
import { NewsPanel } from '../components/NewsPanel.tsx';
import { OddsPanel } from '../components/OddsPanel.tsx';
import { OddsWhy } from '../components/OddsWhy.tsx';
import { RecordDecision } from '../components/RecordDecision.tsx';
import { ScanPanel } from '../components/ScanPanel.tsx';
import { SetupHistoryPanel } from '../components/SetupHistoryPanel.tsx';
import { SizeCheckView } from '../components/SizeCheckView.tsx';
import { TradePlanPanel } from '../components/TradePlanPanel.tsx';
import { useDrawnPlan } from '../components/useDrawnPlan.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { enteredBar, recordBar, type StepId } from './deskSteps.ts';
import { DeskTrigger } from './DeskTrigger.tsx';
import type { useDeskFacts } from './useDeskFacts.ts';

type Desk = ReturnType<typeof useDeskFacts>;

/** A step's own part: the component its tab shows, on the same hooks and stores. */
export function DeskStepBody({ id, desk }: { id: StepId; desk: Desk }) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const oddsRun = useRunState<{ id: string }, Odds>('odds');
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
      // Keyed by the symbol: an earlier symbol's refusal is not shown under this one's row.
      return <DeskTrigger key={symbol} row={desk.row} scan={desk.scan} replay={facts.replay} />;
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
            // The newest Odds Run is this drawing's (its kept Run is fresh) only by its id.
            oddsRun.variables?.id === drawn?.id &&
            oddsRun.data?.explain != null && (
              <OddsWhy e={oddsRun.data.explain} decimals={decimals} />
            )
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
