import {
  ABOVE,
  AGENT_SETS,
  ESTIMATORS,
  FDR_METHODS,
  HORIZONS,
  MEANS,
  QUANT_RANGES,
  SOURCES,
  WHOLE,
} from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

type Numeric = keyof typeof QUANT_RANGES;

const FIELDS: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'window', label: 'Regression window', unit: 'days', step: 1 },
  { key: 'min_half_life', label: 'Shortest half-life', unit: 'days', step: 1 },
  { key: 'max_half_life', label: 'Longest half-life', unit: 'days', step: 1 },
  { key: 'entry', label: 'Candidate beyond |s|', step: 0.05 },
];

const PORTFOLIO: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'cov_window', label: 'Covariance window', unit: 'days', step: 1 },
  { key: 'ewma_lambda', label: 'EWMA decay λ', step: 0.01 },
  { key: 'risk_aversion', label: 'Risk aversion λ', step: 0.5 },
];

const LIMITS: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'cap', label: 'Most in one symbol', unit: 'of the book', step: 0.05 },
  { key: 'l1_limit', label: 'Gross limit (L1)', unit: '× the book', step: 0.1 },
  { key: 'l2', label: 'L2 penalty η', unit: 'variances', step: 0.5 },
  { key: 'turnover_cost', label: 'Turnover cost τ', unit: 'variances', step: 0.1 },
];

const FAMILY: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'fdr_q', label: 'False discovery rate q', step: 0.01 },
  { key: 'family_alpha', label: 'SPA and StepM level α', step: 0.01 },
  { key: 'family_block_days', label: 'Mean block', unit: 'days', step: 1 },
];

const RELATIONS: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'relations_window', label: 'Matrix window', unit: 'days', step: 1 },
  { key: 'map_nodes', label: 'Map nodes', unit: 'stocks', step: 1 },
  { key: 'break_window', label: 'Break window', unit: 'days', step: 1 },
  { key: 'break_coverage', label: 'Range coverage', step: 0.005 },
  { key: 'break_history', label: 'Range history', unit: 'days', step: 1 },
  { key: 'break_min_rows', label: 'Range needs at least', unit: 'days', step: 1 },
  { key: 'factor_window', label: 'Factor window', unit: 'days', step: 1 },
  { key: 'factor_min_days', label: 'Factor regression needs at least', unit: 'days', step: 1 },
  { key: 'factor_t', label: 'Significant factor from |t|', step: 0.1 },
];

const AGENT: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'agent_holdout_pct', label: 'Holdout', unit: '% of the bars', step: 1 },
  { key: 'agent_budget', label: 'Candidates a run', step: 50 },
  { key: 'agent_finalists', label: 'Finalists to the holdout', step: 1 },
  { key: 'agent_proposals', label: 'Proposals a run at most', step: 1 },
  { key: 'agent_horizon', label: 'Horizon', unit: 'bars', step: 1 },
  { key: 'agent_max_atoms', label: 'Conditions a candidate at most', step: 1 },
  { key: 'agent_pair_share', label: 'Pairs', unit: '% of the rest', step: 5 },
];

const SEASONALITY: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'seasonality_min_n', label: 'A cell needs at least', unit: 'days', step: 1 },
  { key: 'seasonality_turn_days', label: 'Turn of the month', unit: 'days after', step: 1 },
  { key: 'seasonality_alpha', label: 'Marked under Holm p', step: 0.01 },
];

const RANKING: { key: Numeric; label: string; unit?: string; step: number }[] = [
  { key: 'ic_min_stocks', label: 'IC needs at least', unit: 'stocks a day', step: 1 },
  { key: 'ranking_quantiles', label: 'Quantiles', step: 1 },
  { key: 'ranking_cost_bps', label: 'Cost a side', unit: 'bps', step: 1 },
  { key: 'ranking_pool', label: 'Candidates with odds', unit: 'stocks', step: 1 },
  { key: 'ranking_candidates', label: 'Board size', unit: 'stocks', step: 1 },
  { key: 'ranking_max_rho', label: 'Most correlation', step: 0.05 },
  { key: 'regime_days', label: 'Regime trend', unit: 'days', step: 1 },
  { key: 'plan_stop_sigma', label: 'Stop', unit: 'σ√h', step: 0.1 },
  { key: 'plan_target_sigma', label: 'Target', unit: 'σ√h', step: 0.1 },
  { key: 'board_bins', label: 'Calibration bins', step: 1 },
];

/** A number field of the Quant settings, its least excluded where `ABOVE` says. */
function bounds(key: Numeric) {
  const [lo, hi] = QUANT_RANGES[key];
  return { ...(ABOVE.has(key) ? { above: lo } : { min: lo }), max: hi };
}

/** The counts of days: a typed 100.5 is kept as 101 (the backend takes integers). */
const whole = (key: Numeric, v: number) => (WHOLE.has(key) ? Math.round(v) : v);

const names = <T extends string>(all: readonly (readonly [T, string])[]) =>
  Object.fromEntries(all) as Record<T, string>;

/**
 * Settings › Quant (QB1, ADR 0142): the residual's regression window and half-life band (the
 * Sectors view's Residuals tab and the Odds tab's s-score source), and the s-score levels the
 * tab marks. A change that would reverse the band is not kept. QB2a (ADR 0143): the Portfolio
 * tab's covariance window and estimator, EWMA's decay, the risk aversion and the mean. QB2b
 * (ADR 0145): the constrained portfolios' limits (the Portfolio tab and the ETF lab). QB3 (ADR
 * 0147): the tests on a family of strategies (a sweep, a leaderboard run, the ETF lab's grid, the
 * Odds tab's sources). QB5 (ADR 0149): the relationships lab's windows, range and map. QB8 (ADR
 * 0155): the ranking's horizons, its test and its board; the board's horizon stays one of the
 * horizons, and moving the board past the candidates with odds moves the other along. DEF13 (ADR
 * 0188): the calculations' own defaults, Seasonality's among them.
 */
export function QuantSettings() {
  const q = useSettingsStore((s) => s.quant);
  const set = useSettingsStore((s) => s.set);

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Residual s-score</legend>
        <div className={styles.fields}>
          {FIELDS.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              {...bounds(f.key)}
              step={f.step}
              onCommit={(v) => {
                const next = { ...q, [f.key]: whole(f.key, v) };
                if (next.min_half_life <= next.max_half_life) {
                  set({ quant: next });
                }
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          Each stock&apos;s daily returns are regressed on SPY and its sector ETF over the window;
          the s-score is shown only when the residual&apos;s half-life is inside the band.{' '}
          <LearnLink target="residual-mean-reversion">How it works</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Portfolio</legend>
        <div className={styles.fields}>
          <SettingChoice
            id="settings-cov-estimator"
            label="Covariance"
            value={q.cov_estimator}
            all={ESTIMATORS.map(([id]) => id)}
            names={names(ESTIMATORS)}
            long
            onChange={(cov_estimator) => {
              set({ quant: { ...q, cov_estimator } });
            }}
          />
          <SettingChoice
            id="settings-mean"
            label="Expected return"
            value={q.mean}
            all={MEANS.map(([id]) => id)}
            names={names(MEANS)}
            onChange={(mean) => {
              set({ quant: { ...q, mean } });
            }}
          />
          {PORTFOLIO.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              min={QUANT_RANGES[f.key][0]}
              max={QUANT_RANGES[f.key][1]}
              step={f.step}
              onCommit={(v) => {
                set({ quant: { ...q, [f.key]: whole(f.key, v) } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          The Sectors view&apos;s Portfolio tab: daily returns over the window, the covariance
          shrunk toward constant correlation (Ledoit-Wolf), weighted toward the last days (EWMA, its
          λ), or each symbol&apos;s Yang-Zhang volatility over the shrunk correlation. The optimum
          maximises the mean less λ/2 times the variance; Bayes-Stein pulls each mean toward the
          minimum variance portfolio&apos;s.{' '}
          <LearnLink target="portfolio-optimization">How it works</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Constraints</legend>
        <div className={styles.fields}>
          {LIMITS.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              {...bounds(f.key)}
              step={f.step}
              onCommit={(v) => {
                set({ quant: { ...q, [f.key]: v } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          The Portfolio tab&apos;s and the ETF lab&apos;s constrained portfolios: long-only with
          each weight at most the cap (raised to 1/N); the sum of the weights&apos; sizes at most
          the L1 limit (1 is long-only, 1.6 a 130/30 book); the covariance plus η average variances
          on its diagonal (0 is minimum variance, a large η 1/N); and τ average variances times the
          weights traded. The agents&apos; capped weighting keeps its own cap of 25%.{' '}
          <LearnLink target="constrained-portfolios">How it works</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Family of strategies</legend>
        <div className={styles.fields}>
          <SettingChoice
            id="settings-fdr-method"
            label="FDR method"
            value={q.fdr_method}
            all={FDR_METHODS.map(([id]) => id)}
            names={names(FDR_METHODS)}
            long
            onChange={(fdr_method) => {
              set({ quant: { ...q, fdr_method } });
            }}
          />
          {FAMILY.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              min={QUANT_RANGES[f.key][0]}
              max={QUANT_RANGES[f.key][1]}
              step={f.step}
              onCommit={(v) => {
                set({ quant: { ...q, [f.key]: whole(f.key, v) } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          A sweep&apos;s points, a leaderboard run&apos;s rows on a symbol and the ETF lab&apos;s
          settings are each one family, tested together against their benchmark on bootstrap draws
          in blocks of the mean length (Settings › Calculations&apos; draws and seed): Romano-Wolf
          StepM decides &ldquo;Survives the family&rdquo; at α, Benjamini-Hochberg (or the stricter
          Benjamini-Yekutieli) gives each a q-value, and Hansen&apos;s SPA asks whether the best is
          better at all. The Odds tab&apos;s sources take the same FDR.{' '}
          <LearnLink target="multiple-testing">How it works</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Relationships</legend>
        <div className={styles.fields}>
          <SettingChoice
            id="settings-relations-source"
            label="Matrix of"
            value={q.relations_source}
            all={SOURCES.map(([id]) => id)}
            names={names(SOURCES)}
            long
            onChange={(relations_source) => {
              set({ quant: { ...q, relations_source } });
            }}
          />
          {RELATIONS.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              min={QUANT_RANGES[f.key][0]}
              max={QUANT_RANGES[f.key][1]}
              step={f.step}
              onCommit={(v) => {
                // A range never needs more days than its history has (DEF13): the other follows.
                const next = { ...q, [f.key]: whole(f.key, v) };
                if (f.key === 'break_min_rows')
                  next.break_history = Math.max(next.break_history, next.break_min_rows);
                if (f.key === 'break_history')
                  next.break_min_rows = Math.min(next.break_min_rows, next.break_history);
                set({ quant: next });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          Sectors › Relations: the correlation matrix of the research universe&apos;s daily returns
          (or their residuals) over the matrix window, denoised by Marchenko-Pastur; a group&apos;s
          map shows at most the map nodes. A stock&apos;s correlation with its sector ETF over the
          break window is a break when it falls below the range that covers this share of its own
          last range-history days (the family&apos;s FDR over the scan, at its q), with at least
          that many of them. Factor exposure regresses daily returns over the factor window, with at
          least that many days, and marks a factor significant from that |t|.{' '}
          <LearnLink target="relationships">How it works</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Ranking</legend>
        <div className={styles.fields} role="group" aria-label="Ranking horizons">
          {HORIZONS.map((h) => (
            <label key={h} className={panel.check}>
              <input
                type="checkbox"
                checked={q.ranking_horizons.includes(h)}
                // The board's horizon stays tested, and at most six are.
                disabled={
                  h === q.ranking_horizon ||
                  (!q.ranking_horizons.includes(h) && q.ranking_horizons.length >= 6)
                }
                title={h === q.ranking_horizon ? 'The board horizon is always tested' : undefined}
                onChange={(event) => {
                  const next = event.target.checked
                    ? HORIZONS.filter((x) => x === h || q.ranking_horizons.includes(x))
                    : q.ranking_horizons.filter((x) => x !== h);
                  if (next.length >= 1 && next.length <= 6 && next.includes(q.ranking_horizon)) {
                    set({ quant: { ...q, ranking_horizons: next } });
                  }
                }}
              />
              {`${format(h, 'count')} d`}
            </label>
          ))}
        </div>
        <div className={styles.fields}>
          <SettingChoice
            id="settings-ranking-horizon"
            label="Board horizon"
            value={String(q.ranking_horizon)}
            all={q.ranking_horizons.map(String)}
            names={Object.fromEntries(
              q.ranking_horizons.map((h) => [String(h), `${format(h, 'count')} days`]),
            )}
            onChange={(v) => {
              const ranking_horizon = q.ranking_horizons.find((h) => String(h) === v);
              if (ranking_horizon !== undefined) set({ quant: { ...q, ranking_horizon } });
            }}
          />
          {RANKING.map((f) => (
            <NumberField
              key={f.key}
              label={f.label}
              unit={f.unit}
              value={q[f.key]}
              {...bounds(f.key)}
              step={f.step}
              onCommit={(v) => {
                const next = { ...q, [f.key]: whole(f.key, v) };
                // The candidates hold the board: moving one past the other moves it along.
                if (f.key === 'ranking_candidates') {
                  next.ranking_pool = Math.max(next.ranking_pool, next.ranking_candidates);
                } else if (f.key === 'ranking_pool') {
                  next.ranking_candidates = Math.min(next.ranking_candidates, next.ranking_pool);
                }
                set({ quant: next });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          Agents › Ranking: each feature&apos;s daily rank-IC with the return over each horizon
          (entered the next close), on days with at least that many stocks, Newey-West t and the
          family&apos;s FDR at its q; its quantiles net of the cost a side, twice. The four features
          in directions set in advance make one composite, tested one-sided at each horizon with its
          own FDR; when it passes at the board&apos;s horizon it ranks the trading universe; the top
          candidates get DT11&apos;s calibrated odds of a plan long at the last close, its stop and
          target that many σ√h away, with the curve, credit, dollar and concentration trends over
          the regime days as sources that must pass out of sample; the board keeps the best expected
          R whose correlation stays under the most, at most its size. A probability&apos;s interval
          counts the past predictions in its calibration bin.{' '}
          <LearnLink target="cross-sectional-ranking">How it works</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Event studies</legend>
        <div className={styles.fields} role="group" aria-label="Event study horizons">
          {HORIZONS.map((h) => (
            <label key={h} className={panel.check}>
              <input
                type="checkbox"
                checked={q.event_horizons.includes(h)}
                // The default horizon stays studied, and at most six are.
                disabled={
                  h === q.event_horizon ||
                  (!q.event_horizons.includes(h) && q.event_horizons.length >= 6)
                }
                title={h === q.event_horizon ? 'The default horizon is always studied' : undefined}
                onChange={(event) => {
                  const next = event.target.checked
                    ? [...q.event_horizons, h].sort((a, b) => a - b)
                    : q.event_horizons.filter((x) => x !== h);
                  if (next.length >= 1 && next.length <= 6) {
                    set({ quant: { ...q, event_horizons: next } });
                  }
                }}
              />
              {`${format(h, 'count')} ${h === 1 ? 'bar' : 'bars'}`}
            </label>
          ))}
        </div>
        <div className={styles.fields}>
          <SettingChoice
            id="settings-event-horizon"
            label="Default horizon"
            value={String(q.event_horizon)}
            all={q.event_horizons.map(String)}
            names={Object.fromEntries(
              q.event_horizons.map((h) => [String(h), `${format(h, 'count')} bars`]),
            )}
            onChange={(v) => {
              const event_horizon = q.event_horizons.find((h) => String(h) === v);
              if (event_horizon !== undefined) set({ quant: { ...q, event_horizon } });
            }}
          />
          <NumberField
            label="Occurrences at least"
            value={q.event_minimum}
            {...bounds('event_minimum')}
            step={1}
            onCommit={(v) => {
              set({ quant: { ...q, event_minimum: whole('event_minimum', v) } });
            }}
          />
        </div>
        <p className={styles.hint}>
          Research › Events: each occurrence&apos;s return from the next bar&apos;s open to the
          close that many bars later, net of costs, at each of these horizons; the default horizon
          is shown first and is the one Watch this follows. A horizon with fewer counted occurrences
          shows its count only. Its test uses the family&apos;s FDR, mean block and the
          calculations&apos; draws above.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Research agent</legend>
        <div className={styles.fields}>
          {AGENT.map(({ key, label, unit, step }) => (
            <NumberField
              key={key}
              label={label}
              unit={unit}
              value={q[key]}
              {...bounds(key)}
              step={step}
              onCommit={(v) => {
                set({ quant: { ...q, [key]: whole(key, v) } });
              }}
            />
          ))}
        </div>
        <div className={styles.fields}>
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={q.agent_nightly}
              onChange={(event) => {
                set({ quant: { ...q, agent_nightly: event.target.checked } });
              }}
            />
            Run every night
          </label>
          <SettingChoice
            id="settings-agent-nightly-set"
            label="Nightly set"
            value={q.agent_nightly_set}
            all={AGENT_SETS.map(([id]) => id)}
            names={names(AGENT_SETS)}
            onChange={(agent_nightly_set) => {
              set({ quant: { ...q, agent_nightly_set } });
            }}
          />
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={q.agent_telegram}
              onChange={(event) => {
                set({ quant: { ...q, agent_telegram: event.target.checked } });
              }}
            />
            Telegram on new nightly proposals
          </label>
        </div>
        <p className={styles.hint}>
          Agents › Research agent: each run searches that many conditions on the bars before the
          holdout (the last share of the set&apos;s bars), sends the best to the holdout and
          proposes those that pass every gate: the family&apos;s FDR over every candidate the
          holdout has judged, StepM, a positive net at double costs and most years positive. A
          candidate joins up to that many conditions: every single one first, then pairs take their
          share of the rest and larger ones what is left. The nightly run (long, this horizon)
          starts after a session&apos;s close; its new proposals go to Telegram when the switch is
          on.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Seasonality</legend>
        <div className={styles.fields}>
          {SEASONALITY.map(({ key, label, unit, step }) => (
            <NumberField
              key={key}
              label={label}
              unit={unit}
              value={q[key]}
              {...bounds(key)}
              step={step}
              onCommit={(v) => {
                set({ quant: { ...q, [key]: whole(key, v) } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          The Statistics tab&apos;s Seasonality: a cell with fewer days has no interval and no test;
          the turn of the month is its last trading day and that many after; a cell is marked where
          its Holm-adjusted p is under this level (its own, not the family&apos;s).{' '}
          <LearnLink target="seasonality">How it is tested</LearnLink>
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Research universe</legend>
        <div className={styles.fields}>
          <NumberField
            label="Daily bars from"
            kind="year"
            value={q.research_from}
            min={QUANT_RANGES.research_from[0]}
            max={QUANT_RANGES.research_from[1]}
            step={1}
            onCommit={(v) => {
              set({ quant: { ...q, research_from: whole('research_from', v) } });
            }}
          />
        </div>
        <p className={styles.hint}>
          The first year of the research universe&apos;s daily bars (Sectors › Universe): every
          member of the S&amp;P 500 since then, today&apos;s and past ones. 2016 is the first year
          Alpaca has, for the past members Yahoo no longer lists. A later year loads less and misses
          more of the market&apos;s history.
        </p>
      </fieldset>
    </>
  );
}
