import { useQueryClient } from '@tanstack/react-query';
import { Fragment, useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  startTrendPassport,
  startTrendPortfolio,
  stopTrendPortfolio,
  useTrendPortfolio,
  type Rhythm,
  type TrendConfig,
} from '../api/trendPortfolio.ts';
import { interestOf } from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import { CsvButton } from './CsvButton.tsx';
import { csvFileName } from './csv.ts';
import { trendPortfolio } from './csvTables.ts';
import f from './ForecastPanel.module.css';
import { format, formatFraction } from './formatNumber.ts';
import t from './Leaderboard.module.css';
import { LearnLink } from './LearnLink.tsx';
import { LeaderboardStatus } from './LeaderboardStatus.tsx';
import { passText, ratio, runningText } from './leaderboardText.ts';
import { ROLES, type ModelRole } from './modelRole.ts';
import { NumberField } from './NumberField.tsx';
import { passportScore } from './passportText.ts';
import { PortfolioDetail } from './PortfolioDetail.tsx';
import styles from './StrategyPanel.module.css';
import { Term } from './Term.tsx';
import { RHYTHMS, timesIn, timeText } from './trendText.ts';
import { heldBy } from './useHeldSubmit.ts';

/** The most symbols it takes (the backend's limit). */
const MAX_SYMBOLS = 40;

/**
 * The trend portfolio (BT2, ADR 0261): one account of many assets, each held by the share of its
 * trend times above cash. Three ways side by side: fixed times, times chosen again in every
 * window, and every choice at once; judged by the run's role as a profile's rows are (BT1).
 */
export function PortfolioBoard() {
  const board = useTrendPortfolio();
  const client = useQueryClient();
  const [draft, setDraft] = useState<TrendConfig | null>(null);
  const [badTimes, setBadTimes] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  /** The row open under itself: null until one is clicked (the top one), '' none. */
  const [shown, setShown] = useState<string | null>(null);
  const calculations = useSettingsStore((s) => s.calculations);
  const { holdout_pct, risk_fall_pct, passport_keep_pct } = calculations;
  const data = board.data;
  if (board.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(board.error)}
      </p>
    );
  }
  if (data === undefined) return null;
  const run = data.run;
  const config = draft ?? run?.config ?? data.defaults;
  const running = (data.running ?? null) !== null;
  const edit = (change: Partial<TrendConfig>) => {
    setDraft({ ...config, ...change });
  };
  const act = (promise: Promise<unknown>) => {
    setError(null);
    promise.then(
      () => client.invalidateQueries({ queryKey: ['leaderboard'] }),
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  const rows = run?.rows ?? [];
  const picked = shown ?? rows[0]?.way;

  return (
    <div className={t.columns}>
      <div>
        <p className={f.note}>
          One account of many assets. Each asset is held by the share of its trend times whose
          return is above cash, 0 to 1, and more of the calmer ones; the rest is cash.{' '}
          <LearnLink target="trend-portfolio">How it works</LearnLink>
        </p>
        <label className={styles.stack}>
          Symbols
          <input
            className={styles.wideInput}
            defaultValue={config.symbols.join(', ')}
            key={config.symbols.join()}
            aria-label="Symbols"
            onBlur={(event) => {
              const symbols = event.target.value
                .split(/[\s,]+/)
                .map((s) => s.trim().toUpperCase())
                .filter((s) => s !== '');
              if (symbols.length > 1) edit({ symbols: symbols.slice(0, MAX_SYMBOLS) });
            }}
          />
        </label>
        <label className={f.field}>
          What the models are for
          <select
            value={config.role}
            onChange={(event) => {
              edit({ role: event.target.value as ModelRole });
            }}
          >
            {Object.entries(ROLES).map(([role, name]) => (
              <option key={role} value={role}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.stack}>
          Trend times to choose from, trading days
          <input
            className={styles.wideInput}
            defaultValue={config.times.join(', ')}
            key={config.times.join()}
            aria-label="Trend times to choose from, trading days"
            aria-invalid={badTimes !== null}
            aria-describedby="trend-times-note"
            onBlur={(event) => {
              const times = timesIn(event.target.value);
              setBadTimes(typeof times === 'string' ? times : null);
              if (typeof times !== 'string') edit({ times });
            }}
          />
          <span id="trend-times-note" className={badTimes === null ? f.note : styles.error}>
            {badTimes ?? config.times.map(timeText).join(', ')}
          </span>
        </label>
        <fieldset className={t.set}>
          <legend>How often it may trade</legend>
          {(Object.entries(RHYTHMS) as [Rhythm, string][]).map(([rhythm, name]) => {
            const on = config.rhythms.includes(rhythm);
            return (
              <label key={rhythm} className={f.check}>
                <input
                  type="checkbox"
                  checked={on}
                  disabled={on && config.rhythms.length === 1}
                  onChange={() => {
                    const all = Object.keys(RHYTHMS) as Rhythm[];
                    edit({
                      rhythms: all.filter((r) => config.rhythms.includes(r) !== (r === rhythm)),
                    });
                  }}
                />
                {name}
              </label>
            );
          })}
        </fieldset>
        <p className={f.note}>
          Search and Average read these choices. Fixed never does: 1, 3, 6 and 12 months, every
          month.
        </p>
        <div className={styles.actions}>
          <NumberField
            label="Times together, at most"
            kind="count"
            value={config.together}
            min={1}
            max={4}
            step={1}
            onCommit={(v) => {
              edit({ together: Math.round(v) });
            }}
          />
          <NumberField
            label="Commission %"
            text="Commission"
            unit="%"
            value={config.cost_pct}
            min={0}
            max={5}
            step={0.01}
            onCommit={(v) => {
              edit({ cost_pct: v });
            }}
          />
          <NumberField
            label="Slippage, bps"
            text="Slippage"
            unit="bps"
            value={config.slippage_bps}
            min={0}
            max={1000}
            step={0.5}
            onCommit={(v) => {
              edit({ slippage_bps: v });
            }}
          />
          <NumberField
            label="In sample, years"
            value={config.in_sample_years}
            min={1}
            max={50}
            step={0.25}
            onCommit={(v) => {
              edit({ in_sample_years: v });
            }}
          />
          <NumberField
            label="Out of sample, years"
            value={config.out_of_sample_years}
            min={0.25}
            max={20}
            step={0.25}
            onCommit={(v) => {
              edit({ out_of_sample_years: v });
            }}
          />
        </div>
        <div className={styles.actions}>
          <Button
            size="sm"
            disabled={running}
            onClick={(e) => {
              if (badTimes !== null || heldBy(e.currentTarget.closest('section'))) return;
              // Settings › Calculations' holdout, fall and rate on idle cash, as on a profile.
              const asked = { ...config, holdout_pct, risk_fall_pct };
              act(startTrendPortfolio({ ...asked, calc: interestOf(calculations) }));
            }}
          >
            Run
          </Button>
          {data.running === 'portfolio' && (
            <Button
              size="sm"
              onClick={() => {
                act(stopTrendPortfolio());
              }}
            >
              Stop
            </Button>
          )}
          <Button
            size="sm"
            disabled={running}
            onClick={() => {
              setDraft(data.defaults);
              setBadTimes(null);
            }}
          >
            Defaults
          </Button>
        </div>
        {run !== null && <LeaderboardStatus run={run} resumes={false} />}
        {data.running && data.running !== 'portfolio' && (
          <p className={f.note} role="status">
            {runningText(data.running)}
          </p>
        )}
        {error !== null && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
      </div>
      <div>
        {run !== null && rows.length > 0 && (
          <>
            <CsvButton
              size="sm"
              name="trend portfolio"
              table={() => trendPortfolio(rows)}
              file={() => csvFileName(['trend-portfolio'])}
            />
            <table className={`${f.table} ${t.compact}`} aria-label="Portfolio rows">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Way</th>
                  <th>
                    <Term note="Its Deflated Sharpe: the choices it searched count as trials">
                      DSR
                    </Term>
                  </th>
                  <th title="Its account out of sample against holding the same assets in equal parts">
                    Passes
                  </th>
                  <th>Return a year</th>
                  <th title="The robustness tests it passed, of those that could run">Robust</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const open = row.way === picked;
                  return (
                    <Fragment key={row.way}>
                      <tr aria-current={open}>
                        <td>{row.rank ?? '—'}</td>
                        <th scope="row">
                          <button
                            type="button"
                            className={styles.link}
                            aria-expanded={open}
                            onClick={() => {
                              setShown(open ? '' : row.way);
                            }}
                          >
                            {row.name}
                          </button>
                        </th>
                        <td>{ratio(row.deflated_sharpe)}</td>
                        <td>{passText(row.passes)}</td>
                        <td>{formatFraction(row.account.strategy.cagr)}</td>
                        <td>{passportScore(row.passport) ?? '—'}</td>
                      </tr>
                      {open && (
                        <tr>
                          <td colSpan={6} className={t.detail}>
                            <PortfolioDetail
                              row={row}
                              run={run}
                              check={
                                data.passport?.board === 'portfolio' &&
                                data.passport.row === row.way
                                  ? data.passport
                                  : null
                              }
                              busy={running}
                              onCheck={() => {
                                act(startTrendPassport(row.way, passport_keep_pct));
                              }}
                            />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
            <p className={f.note}>
              Search is held to {format(run.points, 'count')} tried choices. Fixed counts as one
              here, but its times and this range were set after a look at the same years of these
              ETFs: read its DSR as a best case.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
