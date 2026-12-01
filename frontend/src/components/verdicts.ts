import type { Forecast } from '../api/forecast.ts';
import type { Regime, RegimeLabel } from '../api/regime.ts';
import type { Risk } from '../api/risk.ts';
import type { PlanSummary, TradePlan } from '../api/tradePlan.ts';
import type { Volatility } from '../api/volatility.ts';
import { formatPrice } from './formatNumber.ts';
import { riskHorizonLabel, type RiskView } from './riskView.ts';
import { atLevel } from './forecastOutcome.ts';
import { HORIZON_LABELS, pct0, volScale } from './volatilityFormat.ts';

/**
 * The headline each analysis panel opens on (G2, ADR 0074): the answer first, with the interval, the
 * p-value or the "not tested" the statistics carry, from the response alone. Every function is
 * pure, and its rounding is the one the panel's tables already use.
 */
export interface Verdict {
  /** The status badge: names the verdict in words. */
  badge: string;
  /** The badge reports a rejection (drawn with the down colour beside its words). */
  alert: boolean;
  /** The one key number (20 px) and what it is. */
  key: string;
  keyNote: string;
  caption: string;
  /** Secondary numbers: [label, value]. */
  facts: readonly (readonly [string, string])[];
}

const ALPHA = 0.05;
const f2 = (x: number | null | undefined) =>
  x === null || x === undefined || !Number.isFinite(x) ? '—' : x.toFixed(2);
const pct1 = (x: number | null | undefined) =>
  x === null || x === undefined || !Number.isFinite(x) ? '—' : `${(x * 100).toFixed(1)}%`;
const pct2 = (x: number) => (Number.isFinite(x) ? `${(x * 100).toFixed(2)}%` : '—');

export const REGIME_LABELS: Record<RegimeLabel, string> = {
  trend: 'Trending',
  random: 'Random',
  reversion: 'Mean-reverting',
};

/**
 * Regime: the first word from `label` (the bootstrap test at 5 %), the second from
 * `highVolatility` (calm or wild; none when unknown); the key number is the bootstrap p. "Random"
 * is no evidence of memory, never evidence of none. A chart tint (the 2.49 test) that reads
 * otherwise is said.
 */
export function regimeVerdict(r: Regime): Verdict {
  const mood = r.highVolatility === null ? '' : r.highVolatility ? ' · wild' : ' · calm';
  const caption =
    r.label === 'random'
      ? 'No evidence of memory in the returns at 5 %.'
      : r.label === 'trend'
        ? 'Memory at 5 %: moves tended to continue.'
        : 'Memory at 5 %: moves tended to be undone.';
  const tint =
    r.tint !== null && r.tint !== r.label
      ? ` The chart's tint (the 2.49 test on the past year) reads ${REGIME_LABELS[r.tint]}.`
      : '';
  return {
    badge: `${REGIME_LABELS[r.label]}${mood}`,
    alert: false,
    key: `p = ${r.pBootstrap.toFixed(3)}`,
    keyNote: `bootstrap, ${String(r.window)} bars`,
    caption: caption + tint,
    facts: [
      ['Chow-Denning z', f2(r.cd)],
      [
        'Hurst (window)',
        `${f2(r.hurstWindow)} (a walk: ${f2(r.hurstNull[0])}–${f2(r.hurstNull[1])})`,
      ],
    ],
  };
}

/**
 * Forecast at the last bar ahead: the median close with its 80 % range and P(up); the badge is
 * the model's pinball loss against the naive forecast at that horizon, out of sample, with the
 * count. The response holds no significance test, so it always says "not tested".
 */
export function forecastVerdict(f: Forecast, decimals: number): Verdict | null {
  const h = f.horizons.at(-1);
  if (h === undefined) return null;
  const q = (level: number) => formatPrice(atLevel(f.levels, h.close, level), decimals);
  const rows = f.validation.filter((v) => v.h === h.h);
  const naive = rows.find((v) => v.model === 'naive')?.pinball ?? null;
  const own = rows.find((v) => v.model === f.model);
  const diff =
    naive === null || naive <= 0 || own === undefined ? null : (own.pinball - naive) / naive;
  return {
    badge:
      diff === null
        ? 'Not validated at this horizon'
        : `Loss vs naive ${diff > 0 ? '+' : ''}${(diff * 100).toFixed(1)}% · not tested`,
    alert: false,
    key: q(0.5),
    keyNote: `median close in ${String(h.h)} ${h.h === 1 ? 'bar' : 'bars'}`,
    caption: `80 %: ${q(0.1)} – ${q(0.9)} · P(up) ${pct1(h.pUp)}`,
    facts:
      own === undefined
        ? []
        : [['Out of sample', `${String(own.n)} forecasts, each from its own past`]],
  };
}

/**
 * Risk: the VaR of filtered historical simulation for the side, horizon and level picked (ES
 * second, in money with a position). The backtests are of the next bar only: there the badge is
 * "rejected" when any of the three p-values is below 0.05, else "not rejected" (never "passes");
 * on a longer horizon it says the backtest is of the next bar only.
 */
export function riskVerdict(r: Risk, view: RiskView, position: number | null): Verdict | null {
  const e = r.estimates.find(
    (x) =>
      x.method === 'fhs' &&
      x.tail === view.side &&
      x.level === view.level &&
      x.horizon === view.horizon,
  );
  if (e === undefined) return null;
  const b = r.backtests.find(
    (x) => x.method === 'fhs' && x.tail === view.side && x.level === view.level,
  );
  const ps = b === undefined ? [] : [b.kupiec, b.christoffersen, b.z2P];
  const rejected = ps.some((p) => p !== null && p < ALPHA);
  const badge =
    view.horizon !== 'bar'
      ? 'Backtested on the next bar only'
      : b === undefined
        ? 'No backtest'
        : `Backtest: ${rejected ? 'rejected' : 'not rejected'} at 5 %`;
  const level = `${String(Math.round(view.level * 100))} %`;
  const horizon = riskHorizonLabel(view.horizon).toLowerCase();
  return {
    badge,
    alert: view.horizon === 'bar' && rejected,
    key: pct2(e.var),
    keyNote: `${level} VaR, ${horizon}, ${view.side}`,
    caption: `Historical (FHS). ES ${pct2(e.es)}${
      position === null
        ? ''
        : ` · on ${position.toLocaleString()}: ${(e.es * position).toLocaleString(undefined, {
            maximumFractionDigits: 0,
          })}`
    }`,
    facts:
      b === undefined
        ? []
        : [
            ['Breaches (next bar)', `${String(b.breaches)} / ${b.expected.toFixed(0)}`],
            ['Rate p · cluster p · ES p', [b.kupiec, b.christoffersen, b.z2P].map(f2).join(' · ')],
          ],
  };
}

/** The volatility gauge: a rank 0–100 and, when it is the squeeze's rank, its threshold. */
export interface Gauge {
  rank: number;
  threshold: number | null;
  label: string;
}

/**
 * Volatility: the main horizon's volatility with its 95 % interval; the gauge is the squeeze's
 * rank among the last year with its threshold (or, with no squeeze, the rank in the history); the
 * badge is "In a squeeze" or that same rank, and the expansion's evidence as the panel states it.
 */
export function volatilityVerdict(
  v: Volatility,
  annual: boolean,
): { verdict: Verdict; gauge: Gauge | null } | null {
  const main = v.horizons.find((h) => h.label === v.main);
  if (main === undefined) return null;
  const k = volScale(v, annual);
  const s = v.squeeze;
  const gauge: Gauge | null =
    s !== null && s.rank !== null
      ? { rank: s.rank, threshold: s.threshold, label: 'Rank among the last year' }
      : Number.isFinite(main.rank)
        ? { rank: main.rank, threshold: null, label: 'Rank in the history' }
        : null;
  const ci = (x: number | null) => (x === null ? '—' : (x * k).toFixed(0));
  const evidence =
    s === null || s.p === null || s.ci[0] === null || s.ci[1] === null
      ? null
      : s.ci[0] > s.baseRate
        ? 'more likely than after any bar'
        : s.ci[1] < s.baseRate
          ? 'less likely than after any bar'
          : 'no evidence either way';
  const horizon = HORIZON_LABELS[v.main]?.toLowerCase() ?? v.main;
  return {
    verdict: {
      badge:
        s?.active === true
          ? 'In a squeeze'
          : gauge === null
            ? 'No rank'
            : `Rank ${gauge.rank.toFixed(0)} of 100`,
      alert: false,
      key: `${(main.current * k).toFixed(1)}%`,
      keyNote: `${annual ? 'a year' : 'a bar'}, over a ${horizon}`,
      caption: `95 %: ${ci(main.ci[0])}–${ci(main.ci[1])}% · rank in the history ${main.rank.toFixed(0)}`,
      facts:
        s === null || evidence === null
          ? []
          : [[`×${String(s.factor)} expansion`, `${pct0(s.p)}, ${evidence}`]],
    },
    gauge,
  };
}

/**
 * Trade plan: the expected result in R over the past paths, with no interval on the mean; target
 * first with the range the order inside a bar leaves (not a confidence interval); "no edge" when
 * Kelly is not positive, as the table says.
 */
export function tradePlanVerdict(plan: TradePlan): Verdict {
  const s: PlanSummary | null = plan.summary;
  const r = (x: number | null) => (x === null || !Number.isFinite(x) ? '—' : `${x.toFixed(2)}R`);
  const side = `${plan.side === 'long' ? 'Long' : 'Short'} · ${String(plan.h)} bars`;
  if (s === null) {
    return {
      badge: side,
      alert: false,
      key: '—',
      keyNote: 'expected',
      caption: 'No past path reached the entry.',
      facts: [],
    };
  }
  const noEdge = s.kelly === null || s.kelly <= 0;
  return {
    badge: noEdge ? `${side} · no edge` : side,
    alert: false,
    key: r(s.evR),
    keyNote: `expected (${pct1(s.evReturn)}), ${s.paths.toLocaleString()} past paths`,
    caption: `No interval on the mean. Target first ${pct1(s.pTarget)} (${pct1(
      s.pTargetBounds[0],
    )}–${pct1(s.pTargetBounds[1])} by the order inside a bar), stop first ${pct1(s.pStop)}.`,
    facts: [
      ['Entry filled', pct1(s.pFill)],
      ...(plan.calibration === null
        ? []
        : ([
            [
              'Calibration (Brier)',
              `${plan.calibration.brier.toFixed(3)} vs ${plan.calibration.brierBase.toFixed(3)} base`,
            ],
          ] as const)),
    ],
  };
}
