import type { Forecast } from '../api/forecast.ts';
import type { NewsStudy } from '../api/news.ts';
import type { Regime } from '../api/regime.ts';
import type { Risk } from '../api/risk.ts';
import type { TradePlan } from '../api/tradePlan.ts';
import type { Volatility } from '../api/volatility.ts';
import { format, formatPrice } from './formatNumber.ts';
import { f2, pct2, REGIME_LABELS, rMultiple } from './formatStats.ts';
import { riskHorizonLabel, type RiskView } from './riskView.ts';
import { atLevel } from './forecastOutcome.ts';
import { expansionEvidence, HORIZON_LABELS, volScale } from './volatilityFormat.ts';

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
  /** The key is a statistic (p): its 3 decimals are allowed (`data-digits`, ADR 0105). */
  keyStat?: boolean;
  keyNote: string;
  caption: string;
  /** Secondary numbers: [label, value, a statistic with 3 decimals]. */
  facts: readonly (readonly [string, string, stat?: boolean])[];
}

const ALPHA = 0.05;
// Three decimals beside a 0.05 test, so a p just under or over it reads as such.
const p3 = (x: number | null) => format(x, 'stat');

/**
 * Regime: the first word from `label` (the bootstrap test at 5%), the second from
 * `highVolatility` (calm or wild; none when unknown); the key number is the bootstrap p. "Random"
 * is no evidence of memory, never evidence of none. A chart tint (the 2.49 test) that reads
 * otherwise is said.
 */
export function regimeVerdict(r: Regime): Verdict {
  const mood = r.highVolatility === null ? '' : r.highVolatility ? ' · wild' : ' · calm';
  const caption =
    r.label === 'random'
      ? 'No evidence of memory in the returns at 5%.'
      : r.label === 'trend'
        ? 'Memory at 5%: moves tended to continue.'
        : 'Memory at 5%: moves tended to be undone.';
  const tint =
    r.tint !== null && r.tint !== r.label
      ? ` The chart's tint (the 2.49 test on the past year) reads ${REGIME_LABELS[r.tint]}.`
      : '';
  return {
    badge: `${REGIME_LABELS[r.label]}${mood}`,
    alert: false,
    key: `p = ${p3(r.pBootstrap)}`,
    keyStat: true,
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
 * Forecast at the last bar ahead: the median close with its 80% range and P(up); the badge is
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
        : `Loss vs naive ${format(diff, 'fraction', { signed: true })} · not tested`,
    alert: false,
    key: q(0.5),
    keyNote: `median close in ${String(h.h)} ${h.h === 1 ? 'bar' : 'bars'}`,
    caption: `80%: ${q(0.1)} – ${q(0.9)} · P(up) ${pct2(h.pUp)}`,
    facts:
      own === undefined
        ? []
        : [['Out of sample', `${format(own.n, 'count')} forecasts, each from its own past`]],
  };
}

/**
 * Risk: the VaR of filtered historical simulation for the side, horizon and level picked (ES
 * second, in money with a position). The backtests are of the next bar only: there the badge is
 * "rejected" when any of the three p-values is below 0.05, else "not rejected" (never "passes");
 * on a longer horizon it says the backtest is of the next bar only.
 */
export function riskVerdict(
  r: Risk,
  view: RiskView,
  position: number | null,
  currency?: string,
): Verdict | null {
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
        : `Backtest: ${rejected ? 'rejected' : 'not rejected'} at 5%`;
  const level = `${String(Math.round(view.level * 100))}%`;
  const horizon = riskHorizonLabel(view.horizon).toLowerCase();
  return {
    badge,
    alert: view.horizon === 'bar' && rejected,
    key: pct2(e.var),
    keyNote: `${level} VaR, ${horizon}, ${view.side}`,
    caption: `Historical (FHS). ES ${pct2(e.es)}${
      position === null
        ? ''
        : ` · on ${format(position, 'money', { currency })}: ${format(e.es * position, 'money', { currency })}`
    }`,
    facts:
      b === undefined
        ? []
        : [
            [
              'Breaches (next bar)',
              `${format(b.breaches, 'count')} / ${format(b.expected, 'number')}`,
            ],
            ['Rate p · cluster p · ES p', ps.map(p3).join(' · '), true],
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
 * Volatility: the main horizon's volatility with its 95% interval; the gauge is the squeeze's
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
  const ci = (x: number | null) => format(x === null ? null : x * k, 'number');
  const evidence = expansionEvidence(s);
  const horizon = HORIZON_LABELS[v.main]?.toLowerCase() ?? v.main;
  return {
    verdict: {
      badge:
        s?.active === true
          ? 'In a squeeze'
          : gauge === null
            ? 'No rank'
            : `Rank ${format(gauge.rank, 'count')} of 100 · ${gauge.threshold === null ? 'history' : 'last year'}`,
      alert: false,
      key: format(main.current * k, 'percent'),
      keyNote: `${annual ? 'a year' : 'a bar'}, over a ${horizon}`,
      caption: `95%: ${ci(main.ci[0])}–${ci(main.ci[1])}%${
        Number.isFinite(main.rank) ? ` · rank in the history ${format(main.rank, 'count')}` : ''
      }`,
      facts:
        s === null || evidence === null
          ? []
          : [[`×${String(s.factor)} expansion`, `${pct2(s.p)}, ${evidence}`]],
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
  const s = plan.summary;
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
    key: rMultiple(s.evR),
    keyNote: `expected (${pct2(s.evReturn)}), ${format(s.paths, 'count')} past paths`,
    caption: `No interval on the mean. Target first ${pct2(s.pTarget)} (${pct2(
      s.pTargetBounds[0],
    )}–${pct2(s.pTargetBounds[1])} by the order inside a bar), stop first ${pct2(s.pStop)}.`,
    facts:
      plan.calibration === null
        ? [['Entry filled', pct2(s.pFill)]]
        : [
            ['Entry filled', pct2(s.pFill)],
            [
              'Calibration (Brier)',
              `${format(plan.calibration.brier, 'stat')} vs ${format(plan.calibration.brierBase, 'stat')} base`,
              true,
            ],
          ],
  };
}

/** "+0.12%": a signed excess return. */
const signed = (x: number | null) => format(x, 'fraction', { signed: true });

/**
 * News (E9): the day after an unusual news day (known only at its close), the events' mean
 * absolute excess move over SPY against the other days'. "Bigger moves" only when the events' 95%
 * interval lies wholly above the other days' mean, "Smaller" wholly below; one event has no
 * interval. The direction is a fact with its own interval: without a sentiment it is rarely
 * evidence. Null without an event.
 */
export function newsVerdict(s: NewsStudy): Verdict | null {
  const k = s.offsets.indexOf(1);
  const n = s.events.length;
  if (k < 0 || n === 0) return null;
  const at = (band: NewsStudy['absolute']) =>
    [band.mean[k] ?? null, band.lo[k] ?? null, band.hi[k] ?? null] as const;
  const [size, lo, hi] = at(s.absolute);
  const [drift, dLo, dHi] = at(s.signed);
  const other = s.otherAbsolute;
  const tested = lo !== null && hi !== null && other !== null;
  const badge = !tested
    ? 'Not tested'
    : lo > other
      ? 'Bigger moves'
      : hi < other
        ? 'Smaller moves'
        : 'No evidence';
  const times = size !== null && other !== null && other > 0 ? `×${f2(size / other)}` : '—';
  const caption = !tested
    ? other === null
      ? 'No other day to compare with.'
      : 'One unusual news day: too few for an interval.'
    : badge === 'No evidence'
      ? 'No evidence at 95% that the day after unusual news moves more than other days.'
      : `The day after unusual news moved ${times} the other days' size, at 95%.`;
  const direction =
    dLo === null || dHi === null
      ? 'not tested'
      : dLo > 0
        ? 'up at 95%'
        : dHi < 0
          ? 'down at 95%'
          : 'no evidence';
  return {
    badge,
    alert: false,
    key: `${pct2(size)} vs ${pct2(other)}`,
    keyNote: `the next day's |move|${s.benchmark === null ? '' : ` over ${s.benchmark}`}, after unusual news vs other days`,
    caption,
    facts: [
      ['95% interval', tested ? `${pct2(lo)}–${pct2(hi)} (${times})` : '—'],
      ['Direction', `${signed(drift)} (${direction})`],
      ['Events', `${format(n, 'count')} of ${format(s.unusualDays, 'count')} unusual days`],
    ],
  };
}
