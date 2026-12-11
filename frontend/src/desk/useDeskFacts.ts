import { isIntraday, isSecondInterval } from '../api/bars.ts';
import { useAlerts } from '../api/alerts.ts';
import { useEarnings, useEarningsCheck } from '../api/earnings.ts';
import { useJournal } from '../api/journal.ts';
import { hasNews } from '../api/news.ts';
import { useExits } from '../api/tradeExits.ts';
import { useRunState } from '../api/useSharedRun.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { flatByOf } from '../components/exitRulesView.ts';
import { NEW_BAR, NOT_LAST, oddsFor } from '../components/journalView.ts';
import { isNew } from '../components/newsView.ts';
import { SETUP_DEFAULTS } from '../components/setupHistoryView.ts';
import { useDrawnPlan } from '../components/useDrawnPlan.ts';
import { useNow } from '../components/useNow.ts';
import { useScan } from '../components/useScan.ts';
import { useSizeCheck } from '../components/useSizeCheck.ts';
import { useSymbolNews } from '../components/useSymbolNews.ts';
import { useTradeSpan } from '../components/useTradeSpan.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import type { DeskFacts, OddsFact, RunFact } from './deskSteps.ts';

/** Alert my plan's stop and target alerts (`app.data.alerts.plan_alerts`' titles). */
const PLAN_TITLE = / (?:stop|target) /; // the price may hold a space (a separator)

/** What a Run was sent for: its drawing and the request's plan. */
interface Sent {
  id: string;
  request: { symbol: string; interval: string; entry: number; stop: number; target: number };
}
interface Plan {
  id: string | undefined;
  symbol: string;
  interval: string;
  entry: number;
  stop: number;
  target: number;
}

/** The Run was sent for this drawing as it stands (as the tab's own "stale" reads it). */
const ofThis = (v: Sent | undefined, p: Plan) =>
  v !== undefined &&
  v.id === p.id &&
  v.request.symbol === p.symbol &&
  v.request.interval === p.interval &&
  v.request.entry === p.entry &&
  v.request.stop === p.stop &&
  v.request.target === p.target;

/** A Run in flight or failed for this drawing as it stands, else what the kept Run says. */
function runFact<F extends OddsFact>(
  state: { variables: Sent | undefined; isPending: boolean; isError: boolean },
  plan: Plan,
  kept: F,
): F | 'running' | 'failed' {
  if (!ofThis(state.variables, plan)) return kept;
  return state.isPending ? 'running' : state.isError ? 'failed' : kept;
}

/** Why the Run failed, only when it was sent for this drawing as it stands. */
function runError(
  state: { variables: Sent | undefined; error: Error | null },
  plan: Plan,
): string | null {
  return ofThis(state.variables, plan) ? (state.error?.message ?? null) : null;
}

/**
 * What the Desk's steps read (DT14, ADR 0135): each fact from the hook, the store or the endpoint
 * the step's own tab reads, with the same request, so the Desk shows the tab's answer and asks
 * for nothing new. `row` is the scan's row of the charted symbol (the triggered one of two sides).
 */
export function useDeskFacts() {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const bars = useChartDataStore((s) => s.data?.bars);
  const settings = useSettingsStore((s) => s.desk);
  const clock = useSettingsStore((s) => s.sessionClock);
  const exitKnobs = useSettingsStore((s) => s.exits);
  const daysBack = useSettingsStore((s) => s.news.days_back);
  const { drawn, entry, target, stop, h, cursor } = useDrawnPlan();
  const lastBar = bars?.at(-1)?.time;
  const beforeBar = bars?.at(-2)?.time;

  // DT6: the scan as the Scan tab asks for it.
  const { scan, universe, symbols, listsLoaded } = useScan();
  const rows = scan.data?.rows.filter((r) => r.symbol === symbol) ?? [];
  const row = rows.find((r) => r.state === 'triggered') ?? rows[0] ?? null;

  // DT8: headlines newer than the News tab's last look, and the next report against the trade.
  const { news, info } = useSymbolNews(null);
  const nowS = useNow(null).getTime() / 1000;
  const seen = news.data?.seen ?? null;
  const span = useTradeSpan();
  const report = useEarnings(symbol);
  const held = useEarningsCheck(span === null ? null : { symbol, ...span });

  // DT3: the drawing as it stands, against the exit rules' refusals (a target at the entry is
  // not asked: the endpoint has no reward to measure).
  const flat = entry !== undefined && entry.price === target?.price;
  const exits = useExits(
    entry === undefined || target === undefined || stop === undefined || flat
      ? null
      : {
          symbol,
          interval,
          adjusted,
          time: entry.time,
          entry: entry.price,
          target: target.price,
          stop: stop.price,
          cursor,
          rule: 'manual',
          minutes: SETUP_DEFAULTS.minutes,
          percent: 1,
          k: 2,
          price: null,
          targetR: null,
          targetPrice: null,
          flatBy: isIntraday(interval) ? flatByOf(clock) : null,
          spreadMultiple: exitKnobs.spread_multiple,
        },
  );

  // DT1 and DT11: the kept Runs against the drawing and the chart's last bar.
  const historyRun = useSetupRun((s) => (drawn === undefined ? undefined : s.runs[drawn.id]));
  const oddsRun = useSetupRun((s) => (drawn === undefined ? undefined : s.odds[drawn.id]));
  const historyState = useRunState<Sent, unknown>('setup-history');
  const oddsState = useRunState<Sent, unknown>('odds');
  const now = {
    symbol,
    interval,
    entry: entry?.price ?? 0,
    stop: stop?.price ?? 0,
    target: target?.price ?? 0,
    h,
    bar: lastBar,
  };
  const plan: Plan = { id: drawn?.id, ...now };
  const keptHistory: RunFact =
    historyRun === undefined
      ? 'none'
      : historyRun.symbol !== symbol ||
          historyRun.entry !== now.entry ||
          historyRun.stop !== now.stop ||
          historyRun.target !== now.target
        ? 'moved'
        : historyRun.bar === lastBar
          ? 'fresh'
          : 'new_bar';
  const ranAt = bars?.findLastIndex((b) => b.time === historyRun?.bar) ?? -1;
  const found = oddsFor(oddsRun, { ...now, before: beforeBar });
  const keptOdds: OddsFact =
    oddsRun === undefined
      ? 'none'
      : found.odds !== null
        ? 'fresh'
        : found.missing === NEW_BAR
          ? 'new_bar'
          : found.missing === NOT_LAST
            ? 'not_last'
            : 'moved';

  // DT4 and DT5: the Size & check tab's own request.
  const sizeCheck = useSizeCheck();
  const { sized } = sizeCheck;
  const size = sized.data;

  // DT7: Alert my plan's dated price alerts of the symbol, at this drawing's prices or not. A
  // dated price alert of the user's own is not one: the plan's are titled "<symbol> stop|target …".
  const planned = (useAlerts().data?.alerts ?? []).filter(
    (a) =>
      a.symbol === symbol &&
      a.date !== null &&
      !a.expired &&
      a.body.rule.kind === 'price' &&
      PLAN_TITLE.test(a.title),
  );
  const at = (price: number | undefined) => (a: (typeof planned)[number]) =>
    a.body.rule.kind === 'price' && a.body.rule.level === price;
  const armed = (price: number | undefined) => planned.some((a) => a.active && at(price)(a));
  // An alert at a price that is neither the stop nor the target now: the drawing moved.
  const elsewhere = planned.some((a) => !at(stop?.price)(a) && !at(target?.price)(a));

  // DT13: a decision on this very drawing, recorded since its entry bar.
  const journal = useJournal().data;
  const recorded =
    entry !== undefined &&
    journal?.entries.some(
      (e) =>
        e.void === null &&
        e.decision.symbol === symbol &&
        e.decision.entry === now.entry &&
        e.decision.stop === now.stop &&
        e.decision.target === now.target &&
        e.decision.time >= barSeconds(entry.time),
    ) === true;

  const facts: DeskFacts = {
    symbol,
    replay: cursor !== null,
    seconds: isSecondInterval(interval),
    scan:
      !universe && !listsLoaded
        ? 'loading'
        : !universe && symbols.length === 0
          ? 'empty'
          : scan.isError
            ? 'failed'
            : scan.data === undefined
              ? 'loading'
              : (row?.state ?? 'absent'),
    volumeLow: row?.volume_low === true,
    fresh:
      info !== undefined && !hasNews(info)
        ? 'none'
        : news.isError
          ? 'failed'
          : news.data === undefined
            ? null
            : news.data.bars
                .flatMap((b) => b.headlines)
                .filter((x) => isNew(x.time, seen, nowS, daysBack)).length,
    earnings:
      info === undefined
        ? null
        : info.type !== 'stock'
          ? 'none'
          : report.isError || (span !== null && held.isError)
            ? 'failed'
            : span !== null
              ? (held.data?.status ?? null)
              : report.data === undefined
                ? null
                : report.data.report === null
                  ? 'unknown'
                  : 'outside',
    drawn: drawn !== undefined,
    exits: flat
      ? 'refused'
      : exits.isError
        ? 'failed'
        : exits.data === undefined
          ? 'loading'
          : exits.data.refusals.length > 0
            ? 'refused'
            : 'ok',
    exitsWhy: flat
      ? 'The target is at the entry: no reward to measure'
      : (exits.data?.refusals.map((r) => `${r.reason} Fix: ${r.fix}`).join(' ') ?? null),
    history: runFact(historyState, plan, keptHistory),
    historyBars: bars === undefined || ranAt < 0 ? null : bars.length - 1 - ranAt,
    historyError: runError(historyState, plan),
    historyKept: keptHistory === 'fresh' || keptHistory === 'new_bar',
    odds: runFact(oddsState, plan, keptOdds),
    oddsWhy:
      found.odds === null || found.odds.p !== null ? null : (found.odds.why ?? 'the Run gave none'),
    oddsError: runError(oddsState, plan),
    // The Why step's odds card is the newest Odds Run's, shown only when it is this drawing's.
    oddsCard: oddsState.variables?.id === drawn?.id && oddsState.data !== undefined,
    size: sized.isError
      ? 'failed'
      : size === undefined || sized.isPlaceholderData
        ? 'loading'
        : 'ready',
    sized: (size?.units ?? 0) > 0,
    passed: size?.check.passed === true,
    blocks: size?.check.reasons.filter((r) => r.block).map((r) => r.text) ?? [],
    alerts:
      planned.length === 0
        ? 'none'
        : armed(stop?.price) && armed(target?.price)
          ? 'set'
          : elsewhere
            ? 'moved'
            : 'partial',
    recorded,
    settings,
  };
  return { facts, row, scan: scan.data ?? null, size: sizeCheck };
}
