import { unitsNumber } from '../agents/ticketText.ts';
import { Scale } from 'lucide-react';
import { useState } from 'react';

import { useAccounts } from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { useDayEntryActions, type SizeResponse } from '../api/tradeSize.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDeskStore } from '../store/deskStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import { CheckListSection } from './CheckListSection.tsx';
import { DayEntriesList } from './DayEntriesList.tsx';
import { EmptyState } from './EmptyState.tsx';
import styles from './ForecastPanel.module.css';
import { format } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';
import { RecordDecision } from './RecordDecision.tsx';
import { CRITERIA, freshText, LEVELS, LIMITS } from './sizingView.ts';
import { SizeWhy } from './SizeWhy.tsx';
import { Skeleton } from './Skeleton.tsx';
import { useDrawnPlan } from './useDrawnPlan.ts';
import { useSizeCheck } from './useSizeCheck.ts';
import { VerdictReasons } from './VerdictReasons.tsx';

/** What a Desk step shows of the tab: the size and its limits, the check, or the why card. */
type Part = 'size' | 'check' | 'why';

/**
 * The Trade plan's Size & check tab (DT4, DT5, ADR 0126): the drawing's size under every limit at
 * a fresh price (the binding one marked), Kelly from the History Run's lower bound and the
 * evidence ladder, then the pre-trade check's PASS or BLOCK with every reason and its fix. A
 * ticket that passed can be added to today's entries; any decision, taken or not, can be recorded
 * in the journal (DT13, ADR 0133); nothing is sent anywhere. The Desk (DT14, ADR 0135) shows one
 * `part` of it in each of its steps, and adds nothing to today's entries in a Bar Replay.
 */
export function SizeCheckPanel() {
  return <SizeCheckView size={useSizeCheck()} />;
}

/** The tab's view of one size request's answer; the Desk passes its own, so each of its steps
 *  shows the answer its states are read from. */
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
        <Sized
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

function Sized({
  s,
  stale,
  resting,
  symbol,
  entry,
  stop,
  decimals,
  part,
  noAdd,
}: {
  s: SizeResponse;
  stale: boolean;
  resting: boolean;
  symbol: string;
  entry: number;
  stop: number;
  decimals: number;
  part: Part | undefined;
  /** Why nothing is added to today's entries here, whatever the check says. */
  noAdd: string | undefined;
}) {
  const { add } = useDayEntryActions();
  const neitherWarn = useSettingsStore((x) => x.setupHistory.neither_warn);
  const [confirm, setConfirm] = useState(false);
  const side = s.side === 'long' ? 'Long' : 'Short';
  const loss = s.units * Math.abs(s.price - stop);
  const price = (x: number) => format(x, 'price', { decimals });
  const money = (x: number | null) => format(x, 'money', { currency: '$' });
  const blocked = !s.check.passed || s.units <= 0 || stale || noAdd !== undefined;
  const shows = (x: Part) => part === undefined || part === x;
  const fresh = s.fresh.price;
  // A resting order the price has already gone past would fill at once.
  const past =
    resting &&
    fresh !== null &&
    s.fresh.fresh &&
    (s.side === 'long' ? fresh < entry : fresh > entry);
  return (
    <>
      {shows('size') && (
        <section className={styles.section} aria-label="Size">
          <p className={styles.summary}>
            {side} {unitsNumber(s.units)} at {price(s.price)}: {money(-loss)} at the stop (a plan,
            not a guarantee)
            {s.binding !== null && <>, bound by {LIMITS[s.binding].toLowerCase()}</>}.
            {s.refused === 'stop_side' && ' The stop is on the wrong side of the entry.'}
            {s.refused === 'reward_risk' &&
              ` Reward to risk ${format(s.reward_risk, 'ratio')} is under your minimum (Settings, Day trading); at a fresh price the move may already have happened.`}
          </p>
          <p className={styles.note}>
            Last price: {freshText(s.fresh, decimals)}
            {!s.fresh.fresh && s.fresh.price !== null && ' (too old to size on)'}.
            {s.resized && ` Sized at it, the worse price for a ${s.side}.`}
            {past &&
              ` A resting order at ${price(entry)} is already past it: it would fill at once, at about the last price.`}{' '}
            Account:{' '}
            {s.account.source === 'paper' ? `paper account ${s.account.name ?? ''}` : 'Settings'},{' '}
            {money(s.account.equity)}, cash {money(s.account.cash)}.
          </p>
        </section>
      )}
      {shows('check') && (
        <section className={styles.section} aria-label="Check">
          <h3 className={styles.heading}>Pre-trade check</h3>
          <VerdictReasons verdict={s.check} />
          <p className={styles.note}>
            Today at the stops with this one: {money(-s.check.day_risk)}; with what correlates with
            it: {money(-s.check.correlated)}.
            {s.counted.length > 0 &&
              ` Counted: ${s.counted
                .map(
                  (c) =>
                    `${c.symbol} ${c.side} ${money(-c.loss)}${c.no_stop ? ' (no stop: 1-day 99% VaR)' : ''}${
                      c.rho === null ? '' : `, ρ ${format(c.rho, 'ratio')}`
                    }`,
                )
                .join('; ')}.`}
          </p>
          {confirm ? (
            <div className={styles.summary} role="group" aria-label="Confirm the entry">
              Add {side.toLowerCase()} {unitsNumber(s.units)} at {price(s.price)}, stop{' '}
              {price(stop)}, to today’s entries? Only if you took it: it counts in today’s risk,
              trades and duplicates.{' '}
              <Button
                size="sm"
                variant="primary"
                disabled={add.isPending || blocked}
                onClick={() => {
                  add.mutate(
                    { symbol, side: s.side, entry: s.price, stop, units: s.units },
                    {
                      onSuccess: () => {
                        setConfirm(false);
                      },
                    },
                  );
                }}
              >
                Add it
              </Button>{' '}
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setConfirm(false);
                }}
              >
                Cancel
              </Button>
            </div>
          ) : (
            <Button
              size="sm"
              disabled={blocked}
              title={
                noAdd ??
                (blocked ? 'Only a ticket that passed, with a size, can be added' : undefined)
              }
              onClick={() => {
                setConfirm(true);
              }}
            >
              Add to today’s entries
            </Button>
          )}
          {add.isError && (
            <p className={styles.empty} role="alert">
              Not added: {errorText(add.error)}
            </p>
          )}
        </section>
      )}
      {shows('size') && (
        <section className={styles.section} aria-label="Limits">
          <table className={styles.table} aria-label="Sizing limits">
            <thead>
              <tr>
                <th scope="col">Limit</th>
                <th scope="col">Allows</th>
                <th scope="col">Units</th>
              </tr>
            </thead>
            <tbody>
              {s.rows.map((r) => (
                <tr key={r.id} aria-current={r.id === s.binding ? 'true' : undefined}>
                  <th scope="row">
                    {LIMITS[r.id]}
                    {r.id === s.binding && ' (binding)'}
                  </th>
                  <td>
                    {r.money !== null
                      ? money(r.money)
                      : r.id === 'kelly' && s.kelly === null
                        ? 'Not computed'
                        : 'Off'}
                  </td>
                  <td>{r.units === null ? '—' : unitsNumber(r.units)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={styles.note}>
            {s.kelly === null
              ? 'Kelly: no History Run on this drawing (Run it in the History tab), so the ladder reads it as thin.'
              : `Kelly at the hit rate's lower bound: ${format(s.kelly, 'fraction')} of the account at risk.`}
            {s.neither !== null &&
              ` ${format(s.neither, 'fraction')} of the firings hit neither side: Kelly reads only the target and stop exits.`}
            {s.neither !== null &&
              s.neither > neitherWarn &&
              ` That is over your ${format(neitherWarn, 'fraction')} line (Settings, Day trading): the target or the stop may be too far for the horizon.`}
          </p>
        </section>
      )}
      {shows('why') && <SizeWhy e={s.explain} decimals={decimals} />}
      {shows('size') && (
        <section className={styles.section} aria-label="Evidence ladder">
          <h3 className={styles.heading}>
            Evidence: <Badge>{LEVELS[s.ladder.level]}</Badge> (up to{' '}
            {format(s.ladder.cap, 'fraction')} of the max loss a trade)
          </h3>
          {s.ladder.criteria.length > 0 && (
            <div className={styles.scroll}>
              <table className={styles.table} aria-label="Evidence criteria">
                <thead>
                  <tr>
                    <th scope="col">Criterion</th>
                    <th scope="col">Value</th>
                    <th scope="col">Moderate</th>
                    <th scope="col">Strong</th>
                  </tr>
                </thead>
                <tbody>
                  {s.ladder.criteria.map((c) => (
                    <tr key={c.name}>
                      <th scope="row">{CRITERIA[c.name]}</th>
                      <td>
                        {c.value === null
                          ? 'Not measured'
                          : format(c.value, c.name === 'firings' ? 'count' : 'fraction')}
                      </td>
                      <td>{c.moderate === null ? 'Skipped' : c.moderate ? 'Yes' : 'No'}</td>
                      <td>{c.strong === null ? 'Skipped' : c.strong ? 'Yes' : 'No'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </>
  );
}
