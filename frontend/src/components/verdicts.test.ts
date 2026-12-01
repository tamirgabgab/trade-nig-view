import type { Forecast, Validation } from '../api/forecast.ts';
import { parseNewsStudy } from '../api/news.ts';
import { parseRegime } from '../api/regime.ts';
import { parseRisk, type Risk } from '../api/risk.ts';
import { parseTradePlan, type TradePlan } from '../api/tradePlan.ts';
import { parseVolatility, type Volatility } from '../api/volatility.ts';
import { NEWS_STUDY_BODY } from '../test/newsBody.ts';
import { REGIME_BODY } from '../test/regimeBody.ts';
import { RISK_BODY } from '../test/riskBody.ts';
import { BODY as VOL_BODY } from '../test/volatilityBody.ts';
import {
  forecastVerdict,
  newsVerdict,
  regimeVerdict,
  riskVerdict,
  tradePlanVerdict,
  volatilityVerdict,
} from './verdicts.ts';

describe('regimeVerdict', () => {
  const base = parseRegime(REGIME_BODY);

  it('names a trend at 5 % with its p, mood and tests', () => {
    const v = regimeVerdict(base);
    expect(v.badge).toBe('Trending · wild');
    expect(v.key).toBe('p = 0.010');
    expect(v.keyNote).toBe('bootstrap, 252 bars');
    expect(v.caption).toBe('Memory at 5 %: moves tended to continue.');
    expect(v.facts).toEqual([
      ['Chow-Denning z', '2.90'],
      ['Hurst (window)', '0.62 (a walk: 0.39–0.63)'],
    ]);
  });

  it('says "no evidence" for random, never "no memory", and a calm or unknown mood', () => {
    const v = regimeVerdict({ ...base, label: 'random', tint: 'random', highVolatility: false });
    expect(v.badge).toBe('Random · calm');
    expect(v.caption).toBe('No evidence of memory in the returns at 5 %.');
    expect(regimeVerdict({ ...base, highVolatility: null }).badge).toBe('Trending');
  });

  it('names reversion and a tint that reads otherwise', () => {
    const v = regimeVerdict({ ...base, label: 'reversion', tint: 'random' });
    expect(v.badge).toBe('Mean-reverting · wild');
    expect(v.caption).toBe(
      "Memory at 5 %: moves tended to be undone. The chart's tint (the 2.49 test on the past year) reads Random.",
    );
    expect(regimeVerdict({ ...base, tint: null }).caption).not.toMatch(/tint/);
  });

  it('shows a dash for a missing statistic', () => {
    const v = regimeVerdict({ ...base, cd: null, hurstWindow: null, hurstNull: [null, null] });
    expect(v.facts).toEqual([
      ['Chow-Denning z', '—'],
      ['Hurst (window)', '— (a walk: —–—)'],
    ]);
  });
});

const row = (model: Validation['model'], h: number, pinball: number): Validation => ({
  model,
  h,
  n: 480,
  pinball,
  coverage: [0.5, 0.8, 0.95],
  r2: null,
  hitRate: null,
  pit: [],
});

function forecast(validation: Validation[]): Forecast {
  const close = [90, 94, 97, 100.123, 103, 106, 110];
  return {
    symbol: 'AAPL',
    model: 'c',
    auto: true,
    params: { window: 500, ridge: 100, lags: 3 },
    lastTime: '2026-11-20',
    lastClose: 100,
    levels: [0.025, 0.1, 0.25, 0.5, 0.75, 0.9, 0.975],
    horizons: [1, 5].map((h) => ({
      h,
      open: [],
      high: [],
      low: [],
      close,
      closePercentiles: [],
      pUp: 0.5234,
      expectedRange: 0.02,
    })),
    validation,
    coefficients: [],
    tuning: [],
  };
}

describe('forecastVerdict', () => {
  it('reads the last bar ahead: median, 80 % range, P(up) and the loss against naive', () => {
    const v = forecastVerdict(forecast([row('naive', 5, 0.01), row('c', 5, 0.0097)]), 2);
    expect(v?.key).toBe('100.12');
    expect(v?.keyNote).toBe('median close in 5 bars');
    expect(v?.caption).toBe('80 %: 94.00 – 106.00 · P(up) 52.3%');
    expect(v?.badge).toBe('Loss vs naive -3.0% · not tested');
    expect(v?.facts).toEqual([['Out of sample', '480 forecasts, each from its own past']]);
  });

  it('signs a worse loss with "+" and uses the same horizon only', () => {
    const v = forecastVerdict(
      forecast([
        row('naive', 1, 0.5),
        row('c', 1, 0.1),
        row('naive', 5, 0.01),
        row('c', 5, 0.0102),
      ]),
      2,
    );
    expect(v?.badge).toBe('Loss vs naive +2.0% · not tested');
  });

  it('says "not validated" without a naive loss, a positive one or the model', () => {
    expect(forecastVerdict(forecast([]), 2)?.badge).toBe('Not validated at this horizon');
    expect(forecastVerdict(forecast([row('naive', 5, 0), row('c', 5, 0.1)]), 2)?.badge).toBe(
      'Not validated at this horizon',
    );
    const noModel = forecastVerdict(forecast([row('naive', 5, 0.01), row('a', 5, 0.1)]), 2);
    expect(noModel?.badge).toBe('Not validated at this horizon');
    expect(noModel?.facts).toEqual([]);
  });

  it('has no verdict without horizons, and says one bar in the singular', () => {
    expect(forecastVerdict({ ...forecast([]), horizons: [] }, 2)).toBeNull();
    const one = forecast([]);
    expect(forecastVerdict({ ...one, horizons: one.horizons.slice(0, 1) }, 2)?.keyNote).toBe(
      'median close in 1 bar',
    );
  });
});

describe('riskVerdict', () => {
  const risk = parseRisk(RISK_BODY);
  const view = { side: 'long', horizon: 'bar', level: 0.99 } as const;
  const backtest = risk.backtests[0];
  if (backtest === undefined) throw new Error('fixture');
  const withTest = (patch: Partial<typeof backtest>): Risk => ({
    ...risk,
    backtests: [{ ...backtest, ...patch }],
  });

  it('reads the FHS VaR, its ES in money, and a rejected backtest', () => {
    const v = riskVerdict(risk, view, 10_000);
    expect(v?.key).toBe('5.00%');
    expect(v?.keyNote).toBe('99 % VaR, next bar, long');
    expect(v?.caption).toBe('Historical (FHS). ES 6.00% · on 10,000: 600');
    expect(v?.badge).toBe('Backtest: rejected at 5 %');
    expect(v?.alert).toBe(true);
    expect(v?.facts).toEqual([
      ['Breaches (next bar)', '30 / 10'],
      ['Rate p · cluster p · ES p', '0.000 · — · 0.010'],
    ]);
  });

  it('rejects on any one p below 0.05, and says "not rejected" otherwise', () => {
    const p = { kupiec: 0.5, christoffersen: 0.5, z2P: 0.5 };
    expect(riskVerdict(withTest(p), view, null)?.badge).toBe('Backtest: not rejected at 5 %');
    expect(riskVerdict(withTest(p), view, null)?.alert).toBe(false);
    for (const k of ['kupiec', 'christoffersen', 'z2P'] as const) {
      const v = riskVerdict(withTest({ ...p, [k]: 0.049 }), view, null);
      expect(v?.badge).toBe('Backtest: rejected at 5 %');
    }
    expect(riskVerdict(withTest({ ...p, kupiec: 0.05 }), view, null)?.alert).toBe(false);
    // A p just under 0.05 reads as under it beside the badge.
    expect(riskVerdict(withTest({ ...p, kupiec: 0.046 }), view, null)?.facts[1]?.[1]).toBe(
      '0.046 · 0.500 · 0.500',
    );
    expect(
      riskVerdict(withTest({ kupiec: null, christoffersen: null, z2P: 0.5 }), view, null)?.alert,
    ).toBe(false);
  });

  it('says the backtest is of the next bar only on a longer horizon, and no money without a position', () => {
    const week: Risk = {
      ...risk,
      estimates: risk.estimates.slice(1, 2).map((e) => ({ ...e, method: 'fhs' as const })),
    };
    const v = riskVerdict(week, { ...view, horizon: 'week' }, null);
    expect(v?.badge).toBe('Backtested on the next bar only');
    expect(v?.alert).toBe(false);
    expect(v?.keyNote).toBe('99 % VaR, week, long');
    expect(v?.caption).toBe('Historical (FHS). ES 12.00%');
  });

  it('has no verdict without the FHS estimate, and no facts without a backtest', () => {
    expect(riskVerdict(risk, { ...view, side: 'short' }, null)).toBeNull();
    const v = riskVerdict({ ...risk, backtests: [] }, view, null);
    expect(v?.badge).toBe('No backtest');
    expect(v?.facts).toEqual([]);
  });
});

describe('volatilityVerdict', () => {
  const vol = parseVolatility(VOL_BODY);
  const squeeze = vol.squeeze;
  if (squeeze === null) throw new Error('fixture');
  const withSqueeze = (patch: Partial<typeof squeeze> | null): Volatility => ({
    ...vol,
    squeeze: patch === null ? null : { ...squeeze, ...patch },
  });

  it('reads the main horizon with its interval, and the history rank with no squeeze rank', () => {
    const out = volatilityVerdict(vol, true);
    expect(out?.verdict.key).toBe(`${(0.02 * 100 * Math.sqrt(252)).toFixed(1)}%`);
    expect(out?.verdict.keyNote).toBe('a year, over a month');
    expect(out?.verdict.caption).toBe(
      `95 %: ${(0.015 * 100 * Math.sqrt(252)).toFixed(0)}–—% · rank in the history 70`,
    );
    expect(out?.gauge).toEqual({ rank: 70, threshold: null, label: 'Rank in the history' });
    expect(out?.verdict.badge).toBe('Rank 70 of 100 · history');
    expect(out?.verdict.facts).toEqual([
      ['×1.5 expansion', '25%, no evidence either way (the interval holds the base rate)'],
    ]);
  });

  it('uses the squeeze rank and its threshold, and names an active squeeze', () => {
    const out = volatilityVerdict(withSqueeze({ rank: 4, active: true }), false);
    expect(out?.gauge).toEqual({ rank: 4, threshold: 10, label: 'Rank among the last year' });
    expect(out?.verdict.badge).toBe('In a squeeze');
    expect(out?.verdict.key).toBe('2.0%');
    expect(out?.verdict.keyNote).toBe('a bar, over a month');
    expect(volatilityVerdict(withSqueeze({ rank: 40 }), false)?.verdict.badge).toBe(
      'Rank 40 of 100 · last year',
    );
  });

  it('states the expansion evidence as the details do', () => {
    const fact = (ci: [number | null, number | null], p: number | null = 0.3) =>
      volatilityVerdict(withSqueeze({ ci, p }), true)?.verdict.facts;
    expect(fact([0.2, 0.5])).toEqual([['×1.5 expansion', '30%, more likely than after any bar']]);
    expect(fact([0.01, 0.05])).toEqual([['×1.5 expansion', '30%, less likely than after any bar']]);
    expect(fact([null, 0.5])).toEqual([]);
    expect(fact([0.2, 0.5], null)).toEqual([]);
    expect(volatilityVerdict(withSqueeze(null), true)?.verdict.facts).toEqual([]);
  });

  it('has no gauge without a finite rank, and no verdict without the main horizon', () => {
    const noRank: Volatility = {
      ...vol,
      squeeze: null,
      horizons: vol.horizons.map((h) => ({ ...h, rank: Number.NaN })),
    };
    expect(volatilityVerdict(noRank, true)?.gauge).toBeNull();
    expect(volatilityVerdict(noRank, true)?.verdict.badge).toBe('No rank');
    expect(volatilityVerdict(noRank, true)?.verdict.caption).not.toMatch(/rank|NaN/);
    expect(volatilityVerdict({ ...vol, main: 'quarter' }, true)).toBeNull();
  });
});

describe('tradePlanVerdict', () => {
  const plan = parseTradePlan({
    side: 'long',
    h: 10,
    origin_time: '2026-01-02',
    origin_close: 100,
    sigma: 0.015,
    summary: {
      paths: 1500,
      p_fill: 0.6,
      p_target: 0.3,
      p_stop: 0.6,
      p_neither: 0.1,
      p_target_bounds: [0.28, 0.31],
      bars: 6.5,
      ev_r: 0.123,
      ev_return: 0.004,
      loss_r: -1.04,
      kelly: 0.05,
    },
    multiples: [],
    heat: [],
    reference: null,
    calibration: { n: 36, forecast: [], observed: [], count: [], brier: 0.1, brier_base: 0.2 },
    actual: null,
    actual_r: null,
  });
  const summary = plan.summary;
  if (summary === null) throw new Error('fixture');

  it('reads the expected R with no interval on the mean, and the target range by bar order', () => {
    const v = tradePlanVerdict(plan);
    expect(v.badge).toBe('Long · 10 bars');
    expect(v.key).toBe('0.12R');
    expect(v.keyNote).toBe('expected (0.4%), 1500 past paths');
    expect(v.caption).toBe(
      'No interval on the mean. Target first 30.0% (28.0%–31.0% by the order inside a bar), stop first 60.0%.',
    );
    expect(v.facts).toEqual([
      ['Entry filled', '60.0%'],
      ['Calibration (Brier)', '0.100 vs 0.200 base'],
    ]);
  });

  it('says "no edge" when Kelly is not positive or missing, and a short side', () => {
    const at = (kelly: number | null): TradePlan => ({ ...plan, summary: { ...summary, kelly } });
    expect(tradePlanVerdict(at(0)).badge).toBe('Long · 10 bars · no edge');
    expect(tradePlanVerdict(at(null)).badge).toBe('Long · 10 bars · no edge');
    expect(tradePlanVerdict({ ...plan, side: 'short' }).badge).toBe('Short · 10 bars');
  });

  it('has no calibration fact without one, and says when no path reached the entry', () => {
    expect(tradePlanVerdict({ ...plan, calibration: null }).facts).toEqual([
      ['Entry filled', '60.0%'],
    ]);
    const none = tradePlanVerdict({ ...plan, summary: null });
    expect(none.key).toBe('—');
    expect(none.caption).toBe('No past path reached the entry.');
  });
});

describe('newsVerdict', () => {
  const base = parseNewsStudy(NEWS_STUDY_BODY);
  const next = (band: 'absolute' | 'signed', lo: number | null, hi: number | null) => ({
    ...base,
    [band]: {
      ...base[band],
      lo: base[band].lo.map((x, i) => (base.offsets[i] === 1 ? lo : x)),
      hi: base[band].hi.map((x, i) => (base.offsets[i] === 1 ? hi : x)),
    },
  });

  it("names bigger moves the day after when the interval is above the other days' size", () => {
    const v = newsVerdict(base);
    expect(v?.badge).toBe('Bigger moves');
    expect(v?.key).toBe('2.1% vs 1.3%');
    expect(v?.keyNote).toBe("the next day's |move| over SPY, after unusual news vs other days");
    expect(v?.caption).toBe(
      "The day after unusual news moved ×1.62 the other days' size, at 95 %.",
    );
    expect(v?.facts).toEqual([
      ['95 % interval', '1.6%–2.6% (×1.62)'],
      ['Direction', '+0.10% (no evidence)'],
      ['Events', '12 of 14 unusual days'],
    ]);
  });

  it('says no evidence, smaller, a direction at 95 %, and not tested with one event', () => {
    expect(newsVerdict(next('absolute', 0.012, 0.03))?.badge).toBe('No evidence');
    expect(newsVerdict(next('absolute', 0.005, 0.01))?.badge).toBe('Smaller moves');
    expect(newsVerdict(next('signed', 0.001, 0.004))?.facts[1]).toEqual([
      'Direction',
      '+0.10% (up at 95 %)',
    ]);
    const one = newsVerdict({ ...next('absolute', null, null), events: ['2025-06-02'] });
    expect(one?.badge).toBe('Not tested');
    expect(one?.caption).toBe('One unusual news day: too few for an interval.');
    const alone = newsVerdict({ ...base, otherAbsolute: null });
    expect([alone?.badge, alone?.caption]).toEqual(['Not tested', 'No other day to compare with.']);
  });

  it('has no card without an event, and no benchmark on SPY itself', () => {
    expect(newsVerdict({ ...base, events: [] })).toBeNull();
    expect(newsVerdict({ ...base, benchmark: null })?.keyNote).toBe(
      "the next day's |move|, after unusual news vs other days",
    );
  });
});
