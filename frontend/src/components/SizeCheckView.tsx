import { Scale } from 'lucide-react';

import { useAccounts } from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDeskStore } from '../store/deskStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { CheckListSection } from './CheckListSection.tsx';
import { DayEntriesList } from './DayEntriesList.tsx';
import { EmptyState } from './EmptyState.tsx';
import styles from './ForecastPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { RecordDecision } from './RecordDecision.tsx';
import { SizeAnswer } from './SizeAnswer.tsx';
import { Skeleton } from './Skeleton.tsx';
import { useDrawnPlan } from './useDrawnPlan.ts';
import { useSizeCheck } from './useSizeCheck.ts';

/** What a Desk step shows of the tab: the size and its limits, the check, or the why card. */
export type Part = 'size' | 'check' | 'why';

/**
 * The Trade plan's Size & check tab (DT4, DT5, ADR 0126): the drawing's size under every limit at
 * a fresh price (the binding one marked), Kelly from the History Run's lower bound and the
 * evidence ladder, then the pre-trade check's PASS or BLOCK with every reason and its fix. A
 * ticket that passed can be added to today's entries; any decision, taken or not, can be recorded
 * in the journal (DT13, ADR 0133); nothing is sent anywhere. The Desk (DT14, ADR 0135) shows one
 * `part` of it in each of its steps, and adds nothing to today's entries in a Bar Replay.
 */
export function SizeCheckView({
  size,
  part,
}: {
  size: ReturnType<typeof useSizeCheck>;
  part?: Part;
}) {
  const symbol = useChartStore((s) => s.symbol);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const accounts = (useAccounts().data ?? []).filter((a) => a.status !== 'retired');
  const setChoice = useDeskStore((s) => s.set);
  const { request, sized, accountId, market, resting } = size;

  if (drawn === undefined || entry === undefined || target === undefined || stop === undefined) {
    return (
      <EmptyState
        icon={<Scale size={20} />}
        action={{
          label: 'Pick the Trade plan tool',
          onClick: () => {
            useDrawingStore.getState().setTool('trade_plan', 'measure-tools');
          },
        }}
      >
        Draw a Trade plan first: its entry and stop set the risk a share, its target the reward.
      </EmptyState>
    );
  }
  return (
    <div className={styles.panel}>
      {(part === undefined || part === 'size') && (
        <div className={styles.settings}>
          <label className={styles.field}>
            Account
            <select
              value={accountId}
              onChange={(event) => {
                setChoice({ accountId: event.target.value });
              }}
            >
              <option value="">Settings</option>
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  Paper: {a.name}
                </option>
              ))}
            </select>
          </label>
          <label
            className={styles.check}
            title={cursor === null ? undefined : 'A replay’s entry is in the past'}
          >
            <input
              type="checkbox"
              checked={market && cursor === null}
              disabled={cursor !== null}
              onChange={(event) => {
                setChoice({ market: event.target.checked });
              }}
            />
            Enter now, at the market
          </label>
        </div>
      )}
      {sized.isError ? (
        <p className={styles.empty} role="alert">
          No size: {errorText(sized.error)}
        </p>
      ) : sized.data === undefined ? (
        <Skeleton label="Sizing against your limits…" />
      ) : (
        <SizeAnswer
          // A new drawing, account or entry closes an open confirm.
          key={JSON.stringify(request)}
          s={sized.data}
          stale={sized.isPlaceholderData}
          // A resting order today; a replay's entry is in the past.
          resting={resting}
          symbol={symbol}
          entry={entry.price}
          stop={stop.price}
          decimals={decimals}
          part={part}
          noAdd={
            part !== undefined && cursor !== null
              ? 'A Bar Replay is in the past: nothing is added to today’s entries'
              : undefined
          }
        />
      )}
      {part === undefined && request !== null && sized.data !== undefined && (
        <RecordDecision
          drawingId={drawn.id}
          request={request}
          h={h}
          replay={cursor !== null}
          stale={sized.isPlaceholderData}
        />
      )}
      {(part === undefined || part === 'check') && (
        <>
          <DayEntriesList day={sized.data?.day ?? null} />
          <CheckListSection
            symbol={symbol}
            entry={entry.price}
            stop={stop.price}
            target={target.price}
            accountId={accountId === '' ? null : accountId}
          />
        </>
      )}
      <p className={`${styles.note} ${styles.section}`}>
        Paper only: ChartLab sends no order. The size is a plan, not a guarantee: a stop can fill
        past its price on a gap, and the history behind Kelly and the ladder may not repeat (
        <LearnLink target="trade-sizing">how it is sized and checked</LearnLink>). Not investment
        advice.
      </p>
    </div>
  );
}
