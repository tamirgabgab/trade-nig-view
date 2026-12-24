import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState, type KeyboardEvent } from 'react';

import {
  deleteStrategy,
  fetchStrategy,
  saveStrategy,
  useProfiles,
  useStrategyCatalog,
  type ProfileId,
  type PythonFile,
  type RulesStrategy,
  type SignalKind,
  type Strategy,
} from '../api/strategies.ts';
import { useAssistantInfo, type DraftRun } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { BACKTESTS_DEFAULTS } from '../store/calcSettings.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useProfileStore } from '../store/profileStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { unsaved, useStrategyStore, type CurrentStrategy } from '../store/strategyStore.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import { LearnLink } from './LearnLink.tsx';
import f from './ForecastPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './StrategyPanel.module.css';
import cols from './PanelColumns.module.css';
import { StrategyBacktest } from './StrategyBacktest.tsx';
import { StrategyEvaluate } from './StrategyEvaluate.tsx';
import { StrategyWatchlist } from './StrategyWatchlist.tsx';
import { emptySide, newRow, toStrategy } from './ruleDraft.ts';
import { Leaderboard } from './Leaderboard.tsx';
import { LeaderboardMethod } from './LeaderboardMethod.tsx';
import { ResearchArea } from './ResearchArea.tsx';
import { SavedResearch } from './SavedResearch.tsx';
import { SavedRuns } from './SavedRuns.tsx';
import { SizingEditor } from './SizingEditor.tsx';
import { StrategyAssistant } from './StrategyAssistant.tsx';
import { StrategyEditor } from './StrategyEditor.tsx';
import { StrategyRules } from './StrategyRules.tsx';
import { useChartCurrency } from './useChartCurrency.ts';
import { ProfilePicker } from './ProfilePicker.tsx';
import { useRunForm } from './backtestForm.ts';
import { useChartSignals } from './useChartSignals.ts';
import { datesIn } from './calendar.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import { ClaudeOff } from './ClaudeOff.tsx';
import { InfoPopover } from './InfoPopover.tsx';
import { SectionMenu } from './SectionMenu.tsx';
import { StrategySection } from './StrategySection.tsx';

const ROWS: { kind: SignalKind; label: string; glyph: string; color: string }[] = [
  { kind: 'long_entry', label: 'Long entries', glyph: '▲', color: 'var(--color-up)' },
  { kind: 'long_exit', label: 'Long exits', glyph: '●', color: 'var(--color-up)' },
  { kind: 'short_entry', label: 'Short entries', glyph: '▼', color: 'var(--color-down)' },
  { kind: 'short_exit', label: 'Short exits', glyph: '●', color: 'var(--color-down)' },
  { kind: 'conflict', label: 'Both entries', glyph: '■', color: 'var(--color-warning)' },
];

/** A blank rules strategy: one long entry to start from, with Settings › Backtests' sizing
 *  (DEF6; none at the default, all the equity, as before). */
function newRules(profile: Strategy['profile']): RulesStrategy {
  const blank = toStrategy(
    { profile, description: '' },
    { ...emptySide(), entry: [[newRow()]] },
    emptySide(),
    [],
  );
  const { sizing } = useSettingsStore.getState().backtests;
  const D = BACKTESTS_DEFAULTS.sizing;
  return sizing.kind === D.kind && sizing.value === D.value ? blank : { ...blank, sizing };
}

function pythonStrategy(file: PythonFile, profile: Strategy['profile']): Strategy {
  return {
    kind: 'python',
    profile,
    module: file.module,
    description: file.description,
    params: Object.fromEntries(file.params.map((p) => [p.name, p.default])),
  };
}

/**
 * The Strategy tab (P4 B0): pick a trader profile and a strategy (saved, an example or a Python
 * file in `strategies/`), and see on the chart where it would enter and leave, long and short.
 * In five sections under an anchor menu (UX8): Build, Backtest, Evaluate, Leaderboard, Ideas.
 */
export function StrategyPanel() {
  const profiles = useProfiles().data ?? [];
  const catalog = useStrategyCatalog();
  const profileId = useStrategyStore((s) => s.profile);
  const current = useStrategyStore((s) => s.current);
  const show = useStrategyStore((s) => s.show);
  const { setProfile, choose, edit, setShow } = useStrategyStore.getState();
  const chartInterval = useChartStore((s) => s.interval);
  const setChartInterval = useChartStore((s) => s.setInterval);
  const setSymbol = useChartStore((s) => s.setSymbol);
  const { result, profile, onDecision } = useChartSignals();
  const client = useQueryClient();
  const currency = useChartCurrency();
  const claudeOff = useAssistantInfo().data?.enabled === false;
  // A draft restored after a reload (UX8): its name back in the field, new rules in the editor.
  const [name, setName] = useState(() =>
    current === null || current.source === 'new' ? '' : current.name.replace(/^Example: /, ''),
  );
  const [message, setMessage] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [editing, setEditing] = useState(() => current?.source === 'new');

  const saved = (catalog.data?.saved ?? []).filter((s) => s.profile === profileId);
  const examples = (catalog.data?.examples ?? []).filter((e) => e.strategy.profile === profileId);
  const files = catalog.data?.python ?? [];
  // By the module, not the source: a saved Python strategy shows its file's parameters too.
  const chosen = current?.strategy;
  const file =
    chosen?.kind === 'python' ? files.find((p) => p.module === chosen.module) : undefined;

  const pick = (current: CurrentStrategy | null, defaultName = '') => {
    choose(current);
    setName(defaultName);
    setMessage(null);
  };

  /** Choices made: a saved strategy that arrives after a later one, or after the strategy changed
   *  some other way (a profile, Claude's), is dropped. */
  const choices = useRef(0);
  const onChoose = (value: string) => {
    choices.current += 1;
    const choice = choices.current;
    const before = useStrategyStore.getState().current;
    const [source, ...rest] = value.split(':');
    const key = rest.join(':');
    setEditing(source === 'new');
    if (source === 'new') {
      pick({ source: 'new', name: 'rules', revision: 0, strategy: newRules(profileId) });
    } else if (source === 'saved') {
      fetchStrategy(key).then(
        ({ revision, strategy }) => {
          if (choice !== choices.current || useStrategyStore.getState().current !== before) return;
          pick({ source: 'saved', name: key, revision, strategy }, key);
        },
        (e: unknown) => {
          setMessage(errorText(e));
        },
      );
    } else if (source === 'example') {
      const ex = examples.find((e) => e.name === key);
      if (ex !== undefined) {
        pick(
          { source: 'example', name: key, revision: 0, strategy: ex.strategy },
          key.replace(/^Example: /, ''),
        );
      }
    } else if (source === 'python') {
      const py = files.find((p) => p.module === key);
      if (py !== undefined) {
        pick(
          { source: 'python', name: key, revision: 0, strategy: pythonStrategy(py, profileId) },
          key,
        );
      }
    } else {
      pick(null);
    }
  };

  /** A profile, with the chart moved to its first decision interval unless it is on one. */
  const switchProfile = (id: ProfileId) => {
    setProfile(id);
    useProfileStore.getState().setProfile(id); // the Agents' pickers follow it (UX3)
    const decides = profiles.find((p) => p.id === id)?.decisionIntervals ?? [];
    const first = decides[0];
    if (first !== undefined && !decides.includes(chartInterval)) setChartInterval(first);
  };

  /** Claude's strategy into the tab with the run it suggests: the user checks it and runs it. A
   * saved Python file comes in as that file. */
  const takeFromClaude = (
    strategy: Strategy,
    from: string,
    run: DraftRun,
    note = 'From Claude: check it, then run the backtest.',
  ) => {
    switchProfile(strategy.profile);
    if (run.symbol !== null) setSymbol(run.symbol);
    if (run.interval !== null) setChartInterval(run.interval);
    setEditing(false);
    const source = strategy.kind === 'python' ? 'python' : 'claude';
    const range = { start: run.start, until: run.end };
    pick({ source, name: from, revision: 0, strategy, range }, from);
    setMessage(note);
  };

  const save = () => {
    if (current === null) return;
    const text = name.trim();
    const own = current.source === 'saved' && current.name === text;
    if (text === '') {
      setMessage('Give the strategy a name.');
      return;
    }
    if (!own && (catalog.data?.saved ?? []).some((s) => s.name === text)) {
      setMessage(`There is a strategy “${text}”: choose another name.`);
      return;
    }
    saveStrategy(text, own ? current.revision : 0, current.strategy).then(
      (revision) => {
        const now = useStrategyStore.getState().current;
        choose({ ...current, source: 'saved', name: text, revision });
        // Edits made while it was saving stay, as unsaved changes.
        if (now?.name === current.name && now.source === current.source) edit(now.strategy);
        setMessage(`Saved as “${text}”.`);
        void client.invalidateQueries({ queryKey: ['strategies'] });
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  const remove = () => {
    if (current === null) return;
    setDeleting(false);
    deleteStrategy(current.name, current.revision).then(
      () => {
        pick(null);
        setMessage(`Deleted “${current.name}”.`);
        void client.invalidateQueries({ queryKey: ['strategies'] });
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  const strategy = current?.strategy;
  const maxTrades = strategy?.max_trades ?? profile?.defaultMaxTrades ?? 10;
  const decision = profile?.decisionIntervals[0];

  const runForm = useRunForm();
  /** Ctrl+Enter (⌘ on a Mac) in any field of Build and Backtest runs the backtest (UI1): a number
   *  or a date typed is taken by the field's own Enter first; a dialog over them has its own keys. */
  const runOnCtrlEnter = (e: KeyboardEvent<HTMLElement>) => {
    if (e.key !== 'Enter' || !(e.ctrlKey || e.metaKey) || e.defaultPrevented) return;
    if (!e.currentTarget.contains(e.target as Node)) return;
    e.preventDefault();
    runForm();
  };

  const needsStrategy = <p className={f.empty}>Choose a strategy in Build first.</p>;

  return (
    <div className={f.panel}>
      <SectionMenu />
      {claudeOff && (
        <div className={f.section}>
          <ClaudeOff to="describe a strategy, propose ideas or add leaderboard families" />
        </div>
      )}
      {/* Build beside the backtest and the evaluation when the panel is wide (UT3). */}
      <div className={cols.columns}>
        <div>
          <StrategySection id="build" onKeyDown={runOnCtrlEnter}>
            <div className={styles.profileRow}>
              <ProfilePicker
                value={profileId}
                onChange={switchProfile}
                className={styles.profiles}
              />
              {profile !== undefined && (
                <InfoPopover kind="info" label={`About the ${profile.label} profile`}>
                  <dl className={styles.facts}>
                    <dt>Decides on</dt>
                    <dd>{profile.decisionIntervals.join(' or ')} bars</dd>
                    <dt>Context</dt>
                    <dd>
                      {profile.contextIntervals.length > 0
                        ? `${profile.contextIntervals.join(', ')} (once its bar has closed)`
                        : 'none'}
                    </dd>
                    <dt>Trade cap</dt>
                    <dd>
                      {profile.defaultMaxTrades} a {profile.capPeriod} by default (a parameter)
                    </dd>
                    <dt>Overnight</dt>
                    <dd>{profile.overnight ? 'held' : 'flat at the close'}</dd>
                  </dl>
                  <p>
                    <LearnLink target={`profile-${profile.id.replace('_', '-')}`}>
                      What the {profile.label} profile&apos;s numbers mean
                    </LearnLink>
                  </p>
                </InfoPopover>
              )}
            </div>
            {profile !== undefined && (
              <p className={`${f.note} ${f.section}`}>{profile.description}</p>
            )}

            <StrategyAssistant onUse={takeFromClaude} />

            <div className={f.section}>
              <label className={f.field}>
                Strategy
                <select
                  className={styles.choose}
                  value={current === null ? '' : `${current.source}:${current.name}`}
                  onChange={(event) => {
                    onChoose(event.target.value);
                  }}
                >
                  <option value="">Choose…</option>
                  {current?.source === 'claude' && (
                    <option value={`claude:${current.name}`}>From Claude: {current.name}</option>
                  )}
                  <optgroup label="New">
                    <option value="new:rules">New rules strategy</option>
                  </optgroup>
                  {(
                    [
                      ['Models', saved.filter((s) => s.model)],
                      ['My strategies', saved.filter((s) => !s.model)],
                    ] as const
                  ).map(
                    ([group, items]) =>
                      items.length > 0 && (
                        <optgroup key={group} label={group}>
                          {items.map((s) => (
                            <option key={s.name} value={`saved:${s.name}`}>
                              {s.name}
                            </option>
                          ))}
                        </optgroup>
                      ),
                  )}
                  {examples.length > 0 && (
                    <optgroup label="Examples">
                      {examples.map((e) => (
                        <option key={e.name} value={`example:${e.name}`}>
                          {e.name}
                        </option>
                      ))}
                    </optgroup>
                  )}
                  {[true, false].map((builtin) => {
                    const group = files.filter((p) => p.builtin === builtin);
                    return (
                      group.length > 0 && (
                        <optgroup
                          key={String(builtin)}
                          label={builtin ? 'Built-in daily rules (read only)' : 'Python files'}
                        >
                          {group.map((p) => (
                            <option key={p.module} value={`python:${p.module}`}>
                              {p.module}.py
                            </option>
                          ))}
                        </optgroup>
                      )
                    );
                  })}
                </select>
              </label>
              {current !== null && unsaved(current) && (
                <Badge tone="warning" className={styles.unsaved}>
                  Unsaved changes
                </Badge>
              )}
              {catalog.isError && <p className={styles.error}>{errorText(catalog.error)}</p>}
              {strategy === undefined ? (
                <p className={f.note}>Choose a strategy to see where it would enter and leave.</p>
              ) : (
                <>
                  {strategy.description !== '' && (
                    <p className={f.note}>{datesIn(strategy.description)}</p>
                  )}
                  {strategy.kind === 'rules' ? (
                    <>
                      {editing && profile !== undefined ? (
                        <StrategyEditor strategy={strategy} profile={profile} onChange={edit} />
                      ) : (
                        <StrategyRules strategy={strategy} />
                      )}
                      <button
                        type="button"
                        className={styles.link}
                        aria-pressed={editing}
                        onClick={() => {
                          setEditing(!editing);
                        }}
                      >
                        {editing ? 'Done editing' : 'Edit rules'}
                      </button>
                    </>
                  ) : file?.error ? (
                    <p className={styles.error} role="alert">
                      {file.error}
                    </p>
                  ) : (
                    <div className={f.settings}>
                      {file?.params.map((p) =>
                        p.type === 'bool' ? (
                          <label key={p.name} className={f.check}>
                            <input
                              type="checkbox"
                              checked={strategy.params?.[p.name] === true}
                              onChange={(event) => {
                                edit({
                                  ...strategy,
                                  params: { ...strategy.params, [p.name]: event.target.checked },
                                });
                              }}
                            />
                            {p.label}
                          </label>
                        ) : (
                          <NumberField
                            key={p.name}
                            label={p.label}
                            value={Number(strategy.params?.[p.name] ?? p.default)}
                            min={p.min ?? -1e12}
                            max={p.max ?? 1e12}
                            step={p.type === 'int' ? 1 : 0.1}
                            onCommit={(v) => {
                              const value = p.type === 'int' ? Math.round(v) : v;
                              edit({
                                ...strategy,
                                params: { ...strategy.params, [p.name]: value },
                              });
                            }}
                          />
                        ),
                      )}
                    </div>
                  )}
                  {profile !== undefined && (
                    <div className={f.settings}>
                      <NumberField
                        label={`Trades a ${profile.capPeriod} at most`}
                        value={maxTrades}
                        min={1}
                        max={10_000}
                        step={1}
                        onCommit={(v) => {
                          edit({ ...strategy, max_trades: Math.round(v) });
                        }}
                      />
                    </div>
                  )}
                  <SizingEditor strategy={strategy} currency={currency} onChange={edit} />
                </>
              )}
            </div>

            {strategy !== undefined && (
              <div className={f.section}>
                <Button
                  size="sm"
                  aria-pressed={show}
                  onClick={() => {
                    setShow(!show);
                  }}
                >
                  {show ? 'Hide signals' : 'Show signals on the chart'}
                </Button>
                {show && !onDecision && decision !== undefined && (
                  <p className={f.note}>
                    Signals are computed on the {profile?.decisionIntervals.join(' or ')} bars of
                    this profile.{' '}
                    <Button
                      size="sm"
                      onClick={() => {
                        setChartInterval(decision);
                      }}
                    >
                      Switch the chart to {decision}
                    </Button>
                  </p>
                )}
                {show && result.isError && (
                  <p className={styles.error} role="alert">
                    {errorText(result.error)}
                  </p>
                )}
                {show && result.isFetching && result.data === undefined && (
                  <p className={f.note} role="status">
                    Computing the signals…
                  </p>
                )}
                {show && onDecision && result.data !== undefined && (
                  <>
                    <table className={f.table} aria-label="Signals">
                      <tbody>
                        {ROWS.map((row) => (
                          <tr key={row.kind}>
                            <th scope="row">
                              <span
                                className={styles.glyph}
                                style={{ color: row.color }}
                                aria-hidden
                              >
                                {row.glyph}
                              </span>
                              {row.label}
                            </th>
                            <td>{result.data.times[row.kind].length}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <p className={f.note}>
                      Over {result.data.bars} {result.data.interval} bars, from past bars only. A
                      signal fills at the next open, under the cap.
                    </p>
                  </>
                )}
              </div>
            )}

            {strategy !== undefined && (
              <div className={f.section}>
                <div className={styles.actions}>
                  <label className={`${f.field} ${f.textField}`}>
                    Name
                    <input
                      value={name}
                      maxLength={60}
                      onChange={(event) => {
                        setName(event.target.value);
                      }}
                    />
                  </label>
                  <Button size="sm" onClick={save}>
                    Save strategy
                  </Button>
                  {current?.source === 'saved' && (
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => {
                        setDeleting(true);
                      }}
                    >
                      Delete
                    </Button>
                  )}
                </div>
              </div>
            )}
            {message !== null && (
              <p className={`${f.note} ${f.section}`} role="status">
                {message}
              </p>
            )}
          </StrategySection>
        </div>
        <div>
          <StrategySection id="backtest" onKeyDown={runOnCtrlEnter}>
            {strategy === undefined ? needsStrategy : <StrategyBacktest strategy={strategy} />}
            <SavedRuns />
            <SavedResearch />
          </StrategySection>

          <StrategySection id="evaluate">
            {strategy === undefined ? (
              needsStrategy
            ) : (
              <>
                <StrategyEvaluate strategy={strategy} />
                <StrategyWatchlist strategy={strategy} />
              </>
            )}
          </StrategySection>
        </div>
      </div>

      {/* Full width below: the leaderboard has two columns of its own. */}
      <StrategySection id="leaderboard" actions={<LeaderboardMethod />}>
        <Leaderboard />
      </StrategySection>

      <StrategySection id="ideas">
        <ResearchArea
          onUse={(strategy, from, run, note) => {
            takeFromClaude(strategy, from, run, note);
            setShow(true); // an idea's signals on the chart
          }}
        />
      </StrategySection>

      <p className={`${f.note} ${f.section}`}>Paper research only, not investment advice.</p>
      {deleting && current !== null && (
        <ConfirmDialog
          title={`Delete the strategy “${current.name}”?`}
          message="The saved strategy is removed. Examples and Python files stay."
          confirmLabel="Delete strategy"
          onConfirm={remove}
          onCancel={() => {
            setDeleting(false);
          }}
        />
      )}
    </div>
  );
}
