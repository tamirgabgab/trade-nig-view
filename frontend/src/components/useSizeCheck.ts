import { useQuery } from '@tanstack/react-query';

import { useAccounts } from '../api/accounts.ts';
import { postSize, useDayEntries, type SizeRequest } from '../api/tradeSize.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDeskStore } from '../store/deskStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { oddsFor } from './journalView.ts';
import { useDebounced } from './lab/useDebounced.ts';
import { useDrawnPlan } from './useDrawnPlan.ts';
import { useTradeSpan } from './useTradeSpan.ts';

const REFRESH_MS = 30_000; // the fresh price's age moves on

/**
 * The drawing's size and pre-trade check (DT4, DT5, ADR 0126) as the Size & check tab and the
 * Desk's steps both ask for it: one request, so one answer. The History Run feeds Kelly only
 * while the drawing is the one it ran on; the Odds Run's probability joins the check only on the
 * same drawing and last bar (DT14, ADR 0135).
 */
export function useSizeCheck() {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const sizing = useSettingsStore((s) => s.sizing);
  const check = useSettingsStore((s) => s.check);
  const picked = useDeskStore((s) => s.accountId);
  const accounts = useAccounts().data;
  // A paper account retired since it was picked is no longer one: back to Settings.
  const accountId =
    accounts === undefined || accounts.some((a) => a.id === picked && a.status !== 'retired')
      ? picked
      : '';
  const market = useDeskStore((s) => s.market);
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const run = useSetupRun((s) => (drawn === undefined ? undefined : s.runs[drawn.id]));
  const oddsRun = useSetupRun((s) => (drawn === undefined ? undefined : s.odds[drawn.id]));
  const bar = useChartDataStore((s) => s.data?.bars.at(-1)?.time);
  const before = useChartDataStore((s) => s.data?.bars.at(-2)?.time);
  const entries = useDayEntries();
  const trade = useTradeSpan();
  const live: SizeRequest | null =
    entry === undefined || target === undefined || stop === undefined
      ? null
      : {
          symbol,
          entry: entry.price,
          stop: stop.price,
          target: target.price,
          // A replay's entry is in the past: a fresh price says nothing about it.
          immediate: market && cursor === null,
          model: false,
          account_id: accountId === '' ? null : accountId,
          // The History Run's numbers only while the drawing is the one it ran on.
          edge:
            run?.edge !== undefined &&
            run.symbol === symbol &&
            run.entry === entry.price &&
            run.stop === stop.price &&
            run.target === target.price
              ? run.edge
              : null,
          sizing,
          check,
          // DT8: a report inside the trade is a warning in the check.
          trade,
          // DT11's probability under break-even is a warning too.
          odds_p:
            oddsFor(oddsRun, {
              symbol,
              interval,
              entry: entry.price,
              stop: stop.price,
              target: target.price,
              h,
              bar,
              before,
            }).odds?.p ?? null,
        };
  const request = useDebounced<SizeRequest | null>(live, 300);
  const sized = useQuery({
    // Today's entries count in the check: a change to them asks again.
    queryKey: ['trade-size', request, entries.dataUpdatedAt],
    queryFn: () => postSize(request as SizeRequest),
    enabled: request !== null,
    refetchInterval: REFRESH_MS,
    placeholderData: (previous) => previous,
  });
  return { request, sized, accountId, market, resting: !market && cursor === null };
}
