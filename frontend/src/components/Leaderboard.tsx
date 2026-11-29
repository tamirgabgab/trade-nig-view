import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  saveLeaderboardModel,
  startLeaderboard,
  stopLeaderboard,
  useLeaderboard,
  type LeaderboardConfig,
  type LeaderboardRow,
  type ProfileId,
} from '../api/leaderboard.ts';
import { fetchStrategy } from '../api/strategies.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import f from './ForecastPanel.module.css';
import { formatFraction } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';
import { NumberField } from './NumberField.tsx';
import t from './Leaderboard.module.css';
import styles from './StrategyPanel.module.css';

const PROFILES: [ProfileId, string][] = [
  ['day', 'Day'],
  ['swing', 'Swing'],
  ['position', 'Position'],
  ['long_term', 'Long-term'],
];

const ratio = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : v.toFixed(2);
const same = (a: LeaderboardConfig, b: LeaderboardConfig) =>
  JSON.stringify(a) === JSON.stringify(b);

/**
 * The leaderboard of a profile (P4 B7, ADR 0050): every family of the profile, long only and long
 * and short, walked forward on its symbols together as a background job, ranked by the median
 * out-of-sample Deflated Sharpe; the top row is run once on the holdout; Save stores a row as
 * "<Profile> — vN".
 */
export function Leaderboard() {
  const tabProfile = useStrategyStore((s) => s.profile);
  const [profile, setProfile] = useState<ProfileId>(tabProfile);
  return (
    <section className={f.section} aria-label="Leaderboard">
      <h3 className={f.heading}>Leaderboard</h3>
      <label className={f.field}>
        Profile
        <select
          className={f.select}
          value={profile}
          onChange={(event) => {
            setProfile(event.target.value as ProfileId);
          }}
        >
          {PROFILES.map(([id, label]) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <Board key={profile} profile={profile} />
    </section>
  );
}

function Board({ profile }: { profile: ProfileId }) {
  const board = useLeaderboard(profile);
  const client = useQueryClient();
  const [draft, setDraft] = useState<LeaderboardConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedName, setSavedName] = useState<string | null>(null);
  const [shown, setShown] = useState<string | null>(null);
  const data = board.data;
  if (board.isError) {
    return (
      <p className={styles.error} role="alert">
        {errorText(board.error)}
      </p>
    );
  }
  if (data === undefined) return null;
  if (data.families.length === 0) {
    return <p className={f.note}>No families for this profile yet.</p>;
  }
  const run = data.run;
  const config = draft ?? run?.config ?? data.defaults;
  const running = run?.status === 'running';
  const resume = run !== null && run.status !== 'done' && !running && same(run.config, config);
  const refresh = () => client.invalidateQueries({ queryKey: ['leaderboard', profile] });
  const edit = (change: Partial<LeaderboardConfig>) => {
    setDraft({ ...config, ...change });
  };
  const cost = (change: Partial<LeaderboardConfig['settings']>) => {
    edit({ settings: { ...config.settings, ...change } });
  };
  const act = (promise: Promise<unknown>) => {
    setError(null);
    promise.then(refresh, (e: unknown) => {
      setError(errorText(e));
    });
  };
  const save = (row: LeaderboardRow) => {
    setError(null);
    saveLeaderboardModel(profile, row.family, row.side).then(
      ({ name }) => {
        setSavedName(name);
        void refresh();
        void client.invalidateQueries({ queryKey: ['strategies'] });
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  const open = (name: string) => {
    const { setProfile, choose } = useStrategyStore.getState();
    fetchStrategy(name).then(
      ({ revision, strategy }) => {
        setProfile(profile);
        choose({ source: 'saved', name, revision, strategy });
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  const rows = run?.rows ?? [];
  // The row shown in full: the one clicked, else the top one.
  const picked = shown ?? (rows[0] === undefined ? null : `${rows[0].family}:${rows[0].side}`);
  const detail = rows.find((r) => `${r.family}:${r.side}` === picked);

  return (
    <>
      <p className={f.note}>
        {data.families.map((fam) => `${fam.name} (${String(fam.points)} points)`).join(', ')}: each
        long only, and long and short.
      </p>
      <label className={styles.stack}>
        Symbols
        <input
          className={f.input}
          defaultValue={config.symbols.join(', ')}
          key={config.symbols.join()}
          aria-label="Symbols"
          onBlur={(event) => {
            const symbols = event.target.value
              .split(/[\s,]+/)
              .map((s) => s.trim().toUpperCase())
              .filter((s) => s !== '');
            if (symbols.length > 0) edit({ symbols: symbols.slice(0, 20) });
          }}
        />
      </label>
      <div className={styles.actions}>
        <NumberField
          label="Commission %"
          value={config.settings.cost_pct}
          min={-1e-9}
          max={5}
          step={0.01}
          onCommit={(v) => {
            cost({ cost_pct: v });
          }}
        />
        <NumberField
          label="Slippage, bps"
          value={config.settings.slippage_bps}
          min={-1e-9}
          max={1000}
          step={0.5}
          onCommit={(v) => {
            cost({ slippage_bps: v });
          }}
        />
        <NumberField
          label="Borrow %, a year"
          value={config.settings.borrow_pct}
          min={-1e-9}
          max={100}
          step={0.5}
          onCommit={(v) => {
            cost({ borrow_pct: v });
          }}
        />
        <NumberField
          label="In sample, years"
          value={config.in_sample_years}
          min={0.25 - 1e-9}
          max={50}
          step={0.25}
          onCommit={(v) => {
            edit({ in_sample_years: v });
          }}
        />
        <NumberField
          label="Out of sample, years"
          value={config.out_of_sample_years}
          min={0.05 - 1e-9}
          max={20}
          step={0.25}
          onCommit={(v) => {
            edit({ out_of_sample_years: v });
          }}
        />
      </div>
      <div className={styles.actions}>
        <button
          type="button"
          className={f.button}
          disabled={running}
          onClick={() => {
            act(startLeaderboard(profile, config));
          }}
        >
          {resume ? 'Resume' : 'Run'}
        </button>
        {running && (
          <button
            type="button"
            className={f.button}
            onClick={() => {
              act(stopLeaderboard(profile));
            }}
          >
            Stop
          </button>
        )}
        <button
          type="button"
          className={f.button}
          disabled={running || same(config, data.defaults)}
          onClick={() => {
            setDraft(data.defaults);
          }}
        >
          Defaults
        </button>
      </div>
      <p className={f.note}>
        Each family is walked forward on these symbols together: in each window, the numbers with
        the best median in-sample Sharpe trade every symbol through the next. Ranked by the median
        Deflated Sharpe, deflated by every configuration of every family tried on each symbol; 30
        out-of-sample trades needed. The last 30% of the span is the holdout, run only for the top
        row and for a row you save. Paper research only, not investment advice.{' '}
        <LearnLink target="backtesting-honestly#overfitting">Why so strict</LearnLink>
      </p>
      {run !== null && <Status run={run} />}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {savedName !== null && (
        <p className={f.note} role="status">
          Saved as “{savedName}”.{' '}
          <button
            type="button"
            className={f.button}
            onClick={() => {
              open(savedName);
            }}
          >
            Open in the tab
          </button>
        </p>
      )}
      {rows.length > 0 && (
        <table className={`${f.table} ${t.compact}`} aria-label="Leaderboard rows">
          <thead>
            <tr>
              <th>#</th>
              <th>Family</th>
              <th title="The median out-of-sample Deflated Sharpe">DSR</th>
              <th title="Symbols where it beat buy-and-hold after costs">Beat</th>
              <th>Trades</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const key = `${row.family}:${row.side}`;
              return (
                <tr key={key} aria-current={key === picked}>
                  <td>{row.rank ?? '—'}</td>
                  <th scope="row">
                    <button
                      type="button"
                      className={styles.link}
                      aria-expanded={key === picked}
                      onClick={() => {
                        setShown(key);
                      }}
                    >
                      {row.name}
                    </button>
                    {row.note !== null && row.note !== undefined && (
                      <span className={t.why}>{row.note}</span>
                    )}
                  </th>
                  <td>{ratio(row.median_dsr)}</td>
                  <td>{`${String(row.beat)}/${String(row.scored)}`}</td>
                  <td>{row.trades}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {detail !== undefined && (
        <Detail
          row={detail}
          version={data.saved.length + 1}
          disabled={running || detail.values === null}
          onSave={() => {
            save(detail);
          }}
        />
      )}
      {data.saved.length > 0 && (
        <p className={f.note}>
          Saved models:{' '}
          {data.saved.map((name) => (
            <button
              key={name}
              type="button"
              className={styles.link}
              onClick={() => {
                open(name);
              }}
            >
              {name}
            </button>
          ))}
        </p>
      )}
    </>
  );
}

function Status({ run }: { run: NonNullable<ReturnType<typeof useLeaderboard>['data']>['run'] }) {
  if (run === null) return null;
  const skipped = Object.entries(run.skipped);
  return (
    <>
      {run.status === 'running' && (
        <p className={f.note} role="status">
          <progress max={run.total || 1} value={run.done} aria-label="Leaderboard progress" />{' '}
          {run.total > 0
            ? `${String(run.done)} of ${String(run.total)} windows walked`
            : 'Loading the bars…'}
        </p>
      )}
      {run.status === 'done' && (
        <p className={f.note}>
          Done: data to {run.until}; the holdout from {run.holdout ?? '—'} is seen only by the
          chosen model.
        </p>
      )}
      {run.status === 'stopped' && (
        <p className={f.note}>Stopped: Resume with the same choices continues where it stopped.</p>
      )}
      {run.status === 'failed' && (
        <p className={styles.error} role="alert">
          The run failed: {run.error}
        </p>
      )}
      {skipped.length > 0 && (
        <p className={f.note}>
          Not loaded: {skipped.map(([s, why]) => `${s} (${why})`).join('; ')}
        </p>
      )}
    </>
  );
}

function Detail({
  row,
  version,
  disabled,
  onSave,
}: {
  row: LeaderboardRow;
  version: number;
  disabled: boolean;
  onSave: () => void;
}) {
  const last = row.values;
  const h = row.holdout;
  return (
    <div aria-label={`Details of ${row.name}`}>
      <p className={f.note}>
        <strong>{row.name}.</strong> {row.description}{' '}
        {last !== null
          ? `The last window chose ${row.axes.map((a, i) => `${a} ${String(last[i] ?? '')}`).join(', ')}.`
          : 'No window chose a point.'}{' '}
        Out of sample: median Sharpe {ratio(row.median_sharpe)}, return a year{' '}
        {formatFraction(row.median_return)} against {formatFraction(row.median_hold_return)} for
        buy-and-hold, worst drawdown {formatFraction(row.worst_drawdown)}.
      </p>
      {h !== null && h !== undefined && (
        <p className={f.note} aria-label={`Holdout of ${row.name}`}>
          Holdout from {h.first}: beat buy-and-hold on {h.beat} of {h.symbols.length} symbols;
          median return a year {formatFraction(h.median_return)} against{' '}
          {formatFraction(h.median_hold_return)}; {h.trades} trades.
        </p>
      )}
      <table className={`${f.table} ${t.compact}`} aria-label={`Symbols of ${row.name}`}>
        <thead>
          <tr>
            <th>Symbol</th>
            <th>DSR</th>
            <th>Return</th>
            <th title="Buy-and-hold over the same bars">B&amp;H</th>
            <th>Trades</th>
          </tr>
        </thead>
        <tbody>
          {row.symbols.map((s) => (
            <tr
              key={s.symbol}
              title={
                s.note ??
                `Out of sample ${s.first ?? ''} to ${s.last ?? ''}, ${String(s.trials)} trials`
              }
            >
              <th scope="row">{s.symbol}</th>
              <td>{ratio(s.deflated_sharpe)}</td>
              <td>{formatFraction(s.strategy?.cagr)}</td>
              <td>{formatFraction(s.buy_and_hold?.cagr)}</td>
              <td>{s.strategy?.trades ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <button
        type="button"
        className={f.button}
        disabled={disabled}
        title="Run it on the holdout (if not yet) and save it as a strategy"
        onClick={onSave}
      >
        Save as v{version}
      </button>
    </div>
  );
}
