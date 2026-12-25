import { useQueryClient } from '@tanstack/react-query';
import { Fragment, useRef, useState } from 'react';

import { familyFrom } from '../api/calc.ts';
import { errorText } from '../api/client.ts';
import {
  saveLeaderboardModel,
  startLeaderboard,
  startPassport,
  stopLeaderboard,
  useLeaderboard,
  type LeaderboardConfig,
  type LeaderboardRow,
  type ProfileId,
} from '../api/leaderboard.ts';
import { useAccountModels, useAccounts } from '../api/accounts.ts';
import { fetchStrategy, useProfiles } from '../api/strategies.ts';
import { interestOf } from '../store/calcSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { CsvButton } from './CsvButton.tsx';
import { csvFileName } from './csv.ts';
import { leaderboard } from './csvTables.ts';
import { FamilySummary } from './FamilySummary.tsx';
import { format } from './formatNumber.ts';
import f from './ForecastPanel.module.css';
import t from './Leaderboard.module.css';
import { LeaderboardClaude } from './LeaderboardClaude.tsx';
import { LeaderboardDetail } from './LeaderboardDetail.tsx';
import { LeaderboardStatus } from './LeaderboardStatus.tsx';
import { nextVersion, passText, ratio, runningText, same, sameWalk } from './leaderboardText.ts';
import { LearnLink } from './LearnLink.tsx';
import { CUTS_RISK_NOTE, cutsRisk, noEdgeText, ROLES, type ModelRole } from './modelRole.ts';
import { NumberField } from './NumberField.tsx';
import styles from './StrategyPanel.module.css';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';
import { Term } from './Term.tsx';
import { heldBy } from './useHeldSubmit.ts';

/** The most symbols a leaderboard takes (the backend's limit). */
const MAX_SYMBOLS = 20;
/** The ready list of ETFs of many kinds (BT1), beside the sectors' stocks. */
const DIVERSIFIED = 'Diversified ETFs';

/** One profile's leaderboard: its choices, Run, Stop, the ranked rows and the chosen row. */
export function LeaderboardBoard({ profile }: { profile: ProfileId }) {
  /** The sector the rows are read on (E4); null: all the run's symbols. */
  const [sector, setSector] = useState<string | null>(null);
  const board = useLeaderboard(profile, sector);
  const client = useQueryClient();
  const [draft, setDraft] = useState<LeaderboardConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedName, setSavedName] = useState<string | null>(null);
  /** The row open under itself (UX6): null until one is clicked (the top one), '' none. */
  const [shown, setShown] = useState<string | null>(null);
  /** Rows opened: a strategy that arrives after a later one, or after the strategy changed some
   *  other way, is dropped. */
  const opens = useRef(0);
  // A run takes Settings › Calculations' holdout and minimum trades (DEF6), its rate on idle cash
  // and the risk role's fall (BT1),
  const calculations = useSettingsStore((s) => s.calculations);
  const quant = useSettingsStore((s) => s.quant);
  const { holdout_pct, min_trades, risk_fall_pct, passport_keep_pct } = calculations;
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
  // and Settings › Quant's tests on a family (QB3) with the Calculations' draws and seed.
  const asking = (c: LeaderboardConfig): LeaderboardConfig => ({
    ...c,
    settings: { ...c.settings, calc: interestOf(calculations) },
    holdout_pct,
    min_trades,
    family: familyFrom(quant, calculations),
    role: c.role ?? 'beat', // a run from before the roles had none
    risk_fall_pct,
  });
  const asked = asking(config);
  // One leaderboard runs at a time: another profile's run holds this one's buttons too.
  const running = run?.status === 'running' || (data.running ?? null) !== null;
  const resume = run !== null && run.status !== 'done' && !running && sameWalk(run.config, asked);
  // Every board's (the top bar reads the shared profile's).
  const refresh = () => client.invalidateQueries({ queryKey: ['leaderboard'] });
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
        void client.invalidateQueries({ queryKey: ['accounts'] });
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  const open = (name: string) => {
    const { setProfile, choose } = useStrategyStore.getState();
    opens.current += 1;
    const asked = opens.current;
    const before = useStrategyStore.getState().current;
    fetchStrategy(name).then(
      ({ revision, strategy }) => {
        if (asked !== opens.current || useStrategyStore.getState().current !== before) return;
        setProfile(profile);
        choose({ source: 'saved', name, revision, strategy });
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  const rows = run?.rows ?? [];
  // The account is of all the run's symbols; a sector's rows, and a run from before the roles
  // (BT1), count the symbols that beat buy-and-hold.
  const judged = sector === null && (run?.config.role ?? null) !== null;
  // The sectors some of the run's symbols are in: a choice when they are in more than one.
  const onBoard = data.sectors.filter((s) => s.on_board > 0);
  const symbolCount = onBoard.reduce((n, s) => n + s.on_board, 0);
  // A new run on other symbols: the sector read before is not among them any more.
  if (sector !== null && !(onBoard.length > 1 && onBoard.some((s) => s.sector === sector))) {
    setSector(null);
  }
  // The row shown in full, under it: the one clicked (again: closed), else the top one.
  const picked = shown ?? (rows[0] === undefined ? null : `${rows[0].family}:${rows[0].side}`);
  const version = nextVersion(data.saved);

  return (
    // The choices beside the board when the tab is wide enough for its tables (UT3, BT0).
    <div className={t.columns}>
      <div>
        <p className={f.note}>
          {data.families
            .filter((fam) => !fam.claude)
            .map((fam) => `${fam.name} (${String(fam.points)} points)`)
            .join(', ')}
          : each long only, and long and short{config.short_only && ', and short only'}.
          {(profile === 'day' || profile === 'swing') && (
            <>
              {' '}
              Day and Swing read 5-minute and hourly bars:{' '}
              <LearnLink target="guide-data#the-backfill">backfill them first</LearnLink>.
            </>
          )}
        </p>
        <LeaderboardClaude profile={profile} families={data.families} running={running} />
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
              if (symbols.length > 0) edit({ symbols: symbols.slice(0, MAX_SYMBOLS) });
            }}
          />
        </label>
        <label className={f.field}>
          Fill with a ready list
          <select
            value=""
            onChange={(event) => {
              const list =
                event.target.value === DIVERSIFIED
                  ? data.diversified
                  : data.sectors.find((s) => s.sector === event.target.value)?.stocks;
              if (list !== undefined) edit({ symbols: list.slice(0, MAX_SYMBOLS) });
            }}
          >
            <option value="">Choose a list…</option>
            {data.diversified.length > 0 && (
              <option value={DIVERSIFIED}>
                {DIVERSIFIED} ({data.diversified.length})
              </option>
            )}
            {data.sectors
              .filter((s) => s.stocks.length > 0)
              .map((s) => (
                <option key={s.sector} value={s.sector}>
                  {s.sector} ({Math.min(s.stocks.length, MAX_SYMBOLS)})
                </option>
              ))}
          </select>
        </label>
        <label className={f.field}>
          What the models are for
          <select
            value={asked.role ?? 'beat'}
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
        <p className={f.note}>
          {asked.role === 'risk'
            ? `A row passes when its account has a better Sharpe than holding and falls at most ${format(risk_fall_pct, 'count')}% as far (Settings › Calculations), out of sample and on the holdout.`
            : 'A row passes when its account returns more than holding a year, out of sample and on the holdout.'}{' '}
          Chosen before the run: every row is judged by it.
        </p>
        {run !== null && !sameWalk(run.config, asked) && (
          <p className={f.note}>
            Run with these choices replaces this profile&apos;s last run, and its configurations are
            added to the count each symbol&apos;s Deflated Sharpe is deflated by.
          </p>
        )}
        {run !== null && sameWalk(run.config, asked) && !same(run.config, asked) && (
          <p className={f.note} role="note">
            Its tests on a family used other settings than Settings › Quant&apos;s now: Run tests
            the same rows again from their kept returns, walking nothing.
          </p>
        )}
        <div className={styles.actions}>
          <NumberField
            label="Commission %"
            text="Commission"
            unit="%"
            value={config.settings.cost_pct}
            min={0}
            max={5}
            step={0.01}
            onCommit={(v) => {
              cost({ cost_pct: v });
            }}
          />
          <NumberField
            label="Slippage, bps"
            text="Slippage"
            unit="bps"
            value={config.settings.slippage_bps}
            min={0}
            max={1000}
            step={0.5}
            onCommit={(v) => {
              cost({ slippage_bps: v });
            }}
          />
          <NumberField
            label="Borrow %, a year"
            text="Borrow, a year"
            unit="%"
            value={config.settings.borrow_pct}
            min={0}
            max={100}
            step={0.5}
            onCommit={(v) => {
              cost({ borrow_pct: v });
            }}
          />
          <NumberField
            label="In sample, years"
            value={config.in_sample_years}
            min={0.25}
            max={50}
            step={0.25}
            onCommit={(v) => {
              edit({ in_sample_years: v });
            }}
          />
          <NumberField
            label="Out of sample, years"
            value={config.out_of_sample_years}
            min={0.05}
            max={20}
            step={0.25}
            onCommit={(v) => {
              edit({ out_of_sample_years: v });
            }}
          />
          <label
            className={f.check}
            title="Each family short only too: more trials, so every row is held to a higher bar"
          >
            <input
              type="checkbox"
              checked={config.short_only}
              onChange={(event) => {
                edit({ short_only: event.target.checked });
              }}
            />
            Short only too
          </label>
        </div>
        <div className={styles.actions}>
          <Button
            size="sm"
            disabled={running}
            onClick={(e) => {
              if (!heldBy(e.currentTarget.closest('section')))
                act(startLeaderboard(profile, asked));
            }}
          >
            {resume ? 'Resume' : 'Run'}
          </Button>
          {running && data.running !== 'passport' && (
            <Button
              size="sm"
              onClick={() => {
                act(stopLeaderboard(profile));
              }}
            >
              Stop
            </Button>
          )}
          <Button
            size="sm"
            disabled={running || sameWalk(asked, asking(data.defaults))}
            onClick={() => {
              setDraft(data.defaults);
            }}
          >
            Defaults
          </Button>
        </div>
        {run !== null && <LeaderboardStatus run={run} />}
        {data.running && data.running !== profile && (
          <p className={f.note} role="status">
            {runningText(data.running)}
          </p>
        )}
        {error !== null && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
        {savedName !== null && (
          <SavedModel
            profile={profile}
            name={savedName}
            onOpen={() => {
              open(savedName);
            }}
          />
        )}
      </div>
      <div>
        {rows.length > 0 && onBoard.length > 1 && (
          <label className={f.field}>
            Read the rows on
            <select
              value={sector ?? ''}
              onChange={(event) => {
                setSector(event.target.value === '' ? null : event.target.value);
              }}
            >
              <option value="">All the run&apos;s symbols</option>
              {onBoard.map((s) => (
                <option key={s.sector} value={s.sector}>
                  {s.sector} ({s.on_board} of {symbolCount})
                </option>
              ))}
            </select>
          </label>
        )}
        {sector !== null && !board.isPlaceholderData && (
          <p className={f.note}>
            Read on the run&apos;s symbols in {sector} only: the medians, counts and order are
            theirs. Nothing ran again: each model&apos;s numbers were chosen on all {symbolCount}{' '}
            symbols, a row not ranked on all of them stays unranked, its account is of all of them,
            and Save stores the model as it ran on all.
          </p>
        )}
        {rows.length > 0 && (
          <CsvButton
            size="sm"
            name="leaderboard"
            table={() => leaderboard(rows, judged)}
            file={() => csvFileName(['leaderboard', profile, sector])}
          />
        )}
        {rows.length > 0 && (
          <table
            className={`${f.table} ${t.compact}`}
            aria-label="Leaderboard rows"
            aria-busy={board.isPlaceholderData}
          >
            <thead>
              <tr>
                <th>#</th>
                <th>Family</th>
                <th>
                  <Term note="The median out-of-sample Deflated Sharpe">DSR</Term>
                </th>
                {judged ? (
                  <th title="Its account out of sample against holding, by what the models are for">
                    Passes
                  </th>
                ) : (
                  <th title="Symbols where it beat buy-and-hold after costs">Beat</th>
                )}
                <th>Trades</th>
                <th title="Symbols where it survives the run's rows as one family against buy-and-hold (Romano-Wolf StepM)">
                  Survives
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const key = `${row.family}:${row.side}`;
                const open = key === picked;
                return (
                  <Fragment key={key}>
                    <tr aria-current={open}>
                      <td>{row.rank ?? '—'}</td>
                      <th scope="row">
                        <button
                          type="button"
                          className={styles.link}
                          aria-expanded={open}
                          onClick={() => {
                            setShown(open ? '' : key);
                          }}
                        >
                          {row.name}
                        </button>
                        {row.note !== null && row.note !== undefined && (
                          <span className={t.why}>{row.note}</span>
                        )}
                      </th>
                      <td>{ratio(row.median_dsr)}</td>
                      <td>
                        {judged
                          ? passText(row.passes)
                          : `${format(row.beat, 'count')}/${format(row.scored, 'count')}`}
                      </td>
                      <td>{row.trades}</td>
                      <td>
                        {row.tested === 0
                          ? '—'
                          : `${format(row.survives, 'count')}/${format(row.tested, 'count')}`}
                      </td>
                    </tr>
                    {open && (
                      <tr>
                        <td colSpan={6} className={t.detail}>
                          <LeaderboardDetail
                            row={row}
                            role={run?.config.role ?? null}
                            version={version}
                            disabled={running || row.values === null}
                            check={
                              data.passport?.board === profile && data.passport.row === key
                                ? data.passport
                                : null
                            }
                            busy={running}
                            onCheck={() => {
                              act(startPassport(profile, row.family, row.side, passport_keep_pct));
                            }}
                            onSave={() => {
                              save(row);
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
        )}
        {run !== null && Object.keys(run.family ?? {}).length > 0 && (
          <details>
            <summary>Tests on each symbol&apos;s family</summary>
            {Object.entries(run.family ?? {}).map(([symbol, tests]) => (
              <FamilySummary
                key={symbol}
                f={tests}
                against={`buy-and-hold on ${symbolName(symbol)}`}
                className={f.note}
              />
            ))}
          </details>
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
      </div>
    </div>
  );
}

/**
 * A model just saved (UX6): where it goes next. See its recommendations, Start an account (not
 * on a model that does not do what its role asks, nor when the profile has its account: the
 * reason beside the button), or open it in the tab. One that cuts risk says so (BT1).
 */
function SavedModel({
  profile,
  name,
  onOpen,
}: {
  profile: ProfileId;
  name: string;
  onOpen: () => void;
}) {
  const models = useAccountModels(profile).data;
  const accounts = useAccounts().data;
  const label = useProfiles().data?.find((p) => p.id === profile)?.label ?? profile;
  const edge = models?.find((m) => m.name === name)?.edge;
  const live = accounts?.some(
    (a) => !a.portfolio && a.profile === profile && a.status !== 'retired',
  );
  const blocked =
    edge === false
      ? `It ${noEdgeText(name)}: no account starts on it.`
      : live === true
        ? `The ${label} profile has its account: retire it first.`
        : null;
  const go = (tab: 'recommendations' | 'accounts') => {
    useProfileStore.getState().setProfile(profile);
    useUiStore.getState().openAgents({ tab, model: name });
  };
  return (
    <div className={f.note} role="status">
      <p>
        Saved as “{name}”.{cutsRisk(name) && ` ${CUTS_RISK_NOTE}`}
      </p>
      <div className={t.saved}>
        <Button
          size="sm"
          onClick={() => {
            go('recommendations');
          }}
        >
          See its recommendations
        </Button>
        <Button
          size="sm"
          disabled={blocked !== null || edge === undefined}
          title={blocked ?? undefined}
          aria-describedby={blocked === null ? undefined : 'saved-model-blocked'}
          onClick={() => {
            go('accounts');
          }}
        >
          Start an account
        </Button>
        <Button size="sm" onClick={onOpen}>
          Open in the tab
        </Button>
      </div>
      {blocked !== null && <p id="saved-model-blocked">{blocked}</p>}
    </div>
  );
}
