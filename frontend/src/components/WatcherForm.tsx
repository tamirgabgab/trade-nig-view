import { useState } from 'react';

import { useAlertActions, type AlertBody } from '../api/alerts.ts';
import {
  extendedHoursOn,
  INTERVALS,
  isIntraday,
  isSecondInterval,
  type Interval,
} from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { HIGHER_INTERVALS, useIndicatorList, type OutputInfo } from '../api/indicators.ts';
import { useScreenFields } from '../api/screens.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { RuleGroups } from '../screener/RuleGroups.tsx';
import {
  fieldOptions,
  fromFilters,
  newGroup,
  toFilters,
  UNWATCHABLE,
  withSavedWrittenOut,
  type Group,
} from '../screener/screenDraft.ts';
import { useChartStore } from '../store/chartStore.ts';
import type { FollowUpPlan } from '../store/notificationSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore, type WatcherSeed } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import { FollowUpFields } from './FollowUpFields.tsx';
import confirm from './ConfirmDialog.module.css';
import panel from './IndicatorSettingsPanel.module.css';
import { fromMachine, newMachine, type StateMachine, toMachine } from './machineDraft.ts';
import { MachineFields } from './MachineFields.tsx';
import machines from './machineTemplates.json';
import { ModalShell } from './ModalShell.tsx';
import { NumberField } from './NumberField.tsx';
import { StrategyWatchFields, type WatchedStrategy } from './StrategyWatchFields.tsx';
import { symbolName } from './symbolName.ts';
import form from './SyntheticSymbolDialog.module.css';
import type { WatcherRule } from './useDraftMachine.ts';
import type { OverlayAttrs } from './usePresence.ts';
import { WATCHER_TEMPLATES } from './watcherTemplates.ts';
import styles from './WatcherDialog.module.css';

type Scope = WatcherSeed['scope'];
type Trigger = 'rearm' | 'every';
type Kind = 'rows' | 'machine' | 'strategy';

const SYMBOL = '';
const UNIVERSE = '\u0000trading';
const RESEARCH = '\u0000research';
const WATCH_INTERVALS = INTERVALS.filter((i) => !isSecondInterval(i));

const scopeKey = (s: Scope) =>
  s.universe === 'trading'
    ? UNIVERSE
    : s.universe === 'research'
      ? RESEARCH
      : (s.watchlist ?? SYMBOL);
const scopeOf = (key: string): Scope =>
  key === UNIVERSE
    ? { universe: 'trading' }
    : key === RESEARCH
      ? { universe: 'research' }
      : key === SYMBOL
        ? {}
        : { watchlist: key };

/**
 * Create a watcher (NT2, ADR 0165): LP9's groups on each closed bar of an interval, over the
 * chart's symbol, a watchlist or the trading universe. It fires when the rule turns true (never on
 * history) or once it held for so many bars in a row (LK7), again after so many bars without it
 * (re-arm) or on every turn, with a cooldown in bars. Its rule can be a state machine instead (LK14,
 * ADR 0240), which fires on entering the states marked to ring.
 * Opened from Watch this screen, it starts from the screener's groups and symbols; from a watcher's
 * Edit a copy (LK13), from its whole rule, and can pause it.
 */
export function WatcherForm({ attrs }: { attrs: OverlayAttrs | undefined }) {
  const closeModal = useUiStore((s) => s.closeModal);
  const showToast = useUiStore((s) => s.showToast);
  const showError = useUiStore((s) => s.showError);
  const start = useUiStore((s) => s.watcherSeed);
  const original = start !== null && 'body' in start ? start : null;
  const copied = original?.body.rule.kind === 'watcher' ? original.body.rule : null;
  const seed: WatcherSeed | null =
    original === null
      ? (start as WatcherSeed | null)
      : copied === null
        ? null
        : {
            title: `${original.title.slice(0, 153)} (copy)`,
            filters: copied.filters,
            scope: copied.scope ?? {},
          };
  const charted = useChartStore((s) => s.symbol);
  const symbol = original === null || original.symbol === '*' ? charted : original.symbol;
  const watchlists = useWatchlists().data ?? [];
  const notifications = useSettingsStore((s) => s.notifications);
  const fields = useScreenFields().data;
  const all = useIndicatorList().data ?? [];
  const { create, setActive } = useAlertActions();

  const [title, setTitle] = useState(seed?.title ?? '');
  const [template, setTemplate] = useState('');
  const [scope, setScope] = useState(seed === null ? SYMBOL : scopeKey(seed.scope));
  const [interval, setInterval] = useState<Interval>(copied?.interval ?? '1D');
  const [groups, setGroups] = useState<Group[]>(
    seed === null || copied?.strategy != null || copied?.machine != null
      ? [newGroup()]
      : fromFilters(seed.filters),
  );
  // Rows of conditions, a state machine (LK14), or a Python file's entry (NT3).
  const [kind, setKind] = useState<Kind>(
    copied?.strategy != null ? 'strategy' : copied?.machine != null ? 'machine' : 'rows',
  );
  const [machine, setMachine] = useState(() =>
    copied?.machine == null ? newMachine() : fromMachine(copied.machine),
  );
  const [strategy, setStrategy] = useState<WatchedStrategy>({
    name: '',
    side: 'long',
    ...copied?.strategy,
    params: copied?.strategy?.params ?? {},
  });
  const [trigger, setTrigger] = useState<Trigger>(
    // A machine's is always `every`: rows written in its place start as a new watcher's do.
    original?.trigger === 'every' && copied?.machine == null ? 'every' : 'rearm',
  );
  const [rearmBars, setRearmBars] = useState(
    copied?.rearm_bars ?? notifications.watcher_rearm_bars,
  );
  const [cooldown, setCooldown] = useState(copied?.cooldown ?? 0);
  const [holdBars, setHoldBars] = useState(copied?.hold_bars ?? 1);
  const [extended, setExtended] = useState(copied?.extended ?? false);
  const [telegram, setTelegram] = useState<boolean | null>(original?.body.telegram ?? null);
  const [followUp, setFollowUp] = useState<FollowUpPlan | null>(original?.body.follow_up ?? null); // null: Settings' plan
  const [pause, setPause] = useState(original?.active ?? false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const research = scope === RESEARCH; // once a night, on its daily bars
  const daily = interval === '1D';
  const withExtended = extendedHoursOn(true, interval, true);
  // The rows of the Watch board that the original paused or muted, while it watches the same symbols.
  const rows = seed !== null && scope === scopeKey(seed.scope) ? original?.body : undefined;
  const [paused, muted] = [rows?.paused_symbols ?? [], rows?.muted_symbols ?? []];
  const held = [
    ...(paused.length > 0 ? [`paused ${paused.map(symbolName).join(', ')}`] : []),
    ...(muted.length > 0 ? [`muted ${muted.map(symbolName).join(', ')}`] : []),
  ];
  // The daily fields are a daily bar's: on other bars only the price is one (the bar's close).
  const options = fieldOptions(fields).filter((f) => daily || f.id === 'price');
  const sides = groups.flatMap((g) => g.rows.flatMap((r) => [r.left, r.right]));
  // A mark (Buy, a cross) has a value on its own bar only: a row on it is never false between two
  // of them, so it would fire once and not re-arm. A rule that reads one already keeps it.
  const watched = (id: string, o: OutputInfo) =>
    o.plot !== 'markers' ||
    sides.some((s) => s.kind === 'indicator' && s.id === id && s.output === o.name);
  const indicators = all
    .filter((i) => !UNWATCHABLE.has(i.id) && (isIntraday(interval) || !i.intradayOnly))
    .map((i) => ({ ...i, outputs: i.outputs.filter((o) => watched(i.id, o)) }));
  const longer = research
    ? []
    : HIGHER_INTERVALS.filter((h) => INTERVALS.indexOf(h) > INTERVALS.indexOf(interval));
  const missing =
    seed?.scope.watchlist != null && !watchlists.some((w) => w.name === seed.scope.watchlist);
  const onClose = () => {
    closeModal('watcher');
  };

  const ruleOf = (rows: Group[], states: StateMachine | null): WatcherRule => ({
    kind: 'watcher',
    filters: toFilters(rows),
    ...(kind === 'strategy' && { strategy }),
    ...(states !== null && { machine: states }),
    interval,
    adjusted: copied?.adjusted ?? true,
    extended: extended && withExtended,
    scope: scopeOf(scope),
    hold_bars: kind === 'rows' ? holdBars : 1,
    rearm_bars: rearmBars,
    cooldown: kind === 'machine' ? 0 : cooldown,
  });

  const submit = async () => {
    const name =
      title.trim() ||
      (kind === 'strategy'
        ? strategy.name
        : [...WATCHER_TEMPLATES, ...machines]
            .find((t) => t.id === template)
            ?.label.split(' (')[0]) ||
      'Watcher';
    setBusy(true);
    let written: Group[];
    let states: StateMachine | null;
    try {
      written = kind === 'rows' ? await withSavedWrittenOut(groups, interval) : []; // full text
      states = kind === 'machine' ? await toMachine(machine, interval) : null;
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
      return;
    }
    const body: AlertBody = {
      symbol,
      title: name,
      trigger: kind === 'machine' ? 'every' : trigger, // its states say when it fires
      active: true,
      rule: ruleOf(written, states),
      ...(telegram !== null && { telegram }),
      ...(paused.length > 0 && { paused_symbols: paused }),
      ...(muted.length > 0 && { muted_symbols: muted }),
      // A strategy takes its side and exits from its file; it has no exit condition here.
      ...(followUp !== null && {
        follow_up: kind === 'strategy' ? { ...followUp, exit: 'none', exit_expr: null } : followUp,
      }),
    };
    try {
      const made = await create(body);
      onClose();
      showToast(`Created watcher: ${name}${made.note === null ? '' : `. ${made.note}`}`);
      if (original !== null && pause)
        await setActive(original.id, false).catch((e: unknown) => {
          showError(`${original.title} is still active, so both ring: ${errorText(e)}`);
        });
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  };

  return (
    <ModalShell
      title={original === null ? 'Create watcher' : 'Edit a copy of a watcher'}
      attrs={attrs}
      guide="guide-chart#watchers"
      onClose={onClose}
      className={styles.dialog}
    >
      <form
        className={form.form}
        noValidate // the rows' value fields step by 1; the server checks the rule
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <div className={styles.row}>
          <label>
            Name
            <input
              aria-label="Watcher name"
              className={panel.control}
              value={title}
              maxLength={160}
              placeholder="Watcher"
              onChange={(e) => {
                setTitle(e.target.value);
              }}
            />
          </label>
          <label>
            Rule
            <select
              aria-label="Watcher rule kind"
              className={panel.control}
              value={kind}
              onChange={(e) => {
                setKind(e.target.value as Kind);
                setTemplate('');
                setError(null);
              }}
            >
              <option value="rows">Conditions and expressions</option>
              <option value="machine">A state machine</option>
              <option value="strategy">A Python strategy</option>
            </select>
          </label>
          {kind !== 'strategy' && (
            <label>
              Template
              <select
                aria-label="Watcher template"
                className={panel.control}
                value={template}
                onChange={(e) => {
                  const id = e.target.value;
                  const rows = WATCHER_TEMPLATES.find((t) => t.id === id);
                  const states = machines.find((t) => t.id === id);
                  setTemplate(id);
                  if (rows !== undefined) setGroups(rows.groups());
                  else if (states !== undefined) setMachine(fromMachine(states.machine));
                  else return;
                  setInterval('1D');
                  setError(null);
                }}
              >
                <option value="">Your own rule</option>
                {(kind === 'rows' ? WATCHER_TEMPLATES : machines).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.label}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        <div className={styles.row}>
          <label>
            Watch
            <select
              aria-label="Watcher symbols"
              className={panel.control}
              value={scope}
              onChange={(e) => {
                setScope(e.target.value);
                if (e.target.value === RESEARCH) setInterval('1D');
                setError(null);
              }}
            >
              <option value={SYMBOL}>This symbol: {symbolName(symbol)}</option>
              <option value={UNIVERSE}>The trading universe</option>
              <option value={RESEARCH}>The research universe (nightly)</option>
              {missing && (
                <option value={seed.scope.watchlist ?? ''}>
                  Watchlist: {seed.scope.watchlist} (missing)
                </option>
              )}
              {watchlists.map((w) => (
                <option key={w.name} value={w.name}>
                  Watchlist: {w.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Bars
            <select
              aria-label="Watcher interval"
              className={panel.control}
              value={interval}
              disabled={research}
              onChange={(e) => {
                setInterval(e.target.value as Interval);
                setError(null);
              }}
            >
              {WATCH_INTERVALS.map((i) => (
                <option key={i} value={i}>
                  {i}
                </option>
              ))}
            </select>
          </label>
          {withExtended && (
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={extended}
                onChange={(e) => {
                  setExtended(e.target.checked);
                }}
              />
              Extended hours
            </label>
          )}
        </div>
        {kind === 'strategy' ? (
          <StrategyWatchFields value={strategy} onChange={setStrategy} />
        ) : kind === 'machine' ? (
          <MachineFields
            key={template}
            value={machine}
            onChange={(next) => {
              setMachine(next);
              setError(null);
            }}
            interval={interval}
            extended={extended && withExtended}
            symbol={symbol}
            rule={ruleOf([], null)}
            side={(followUp ?? notifications.follow_up.plan).side}
            error={error}
          />
        ) : (
          <RuleGroups
            groups={groups}
            onChange={(next) => {
              setGroups(next);
              setError(null);
            }}
            indicators={indicators}
            intervals={longer}
            fields={options}
            own={`${interval} bars`}
            interval={interval}
            extended={extended && withExtended}
          />
        )}
        {kind !== 'machine' && (
          <div className={styles.row}>
            <label>
              Fire
              <select
                aria-label="Watcher trigger"
                className={panel.control}
                value={trigger}
                onChange={(e) => {
                  setTrigger(e.target.value === 'every' ? 'every' : 'rearm');
                }}
              >
                <option value="rearm">When it turns true, re-arming</option>
                <option value="every">Every time it turns true</option>
              </select>
            </label>
            {kind === 'rows' && (
              <NumberField
                label="Held for (bars)"
                value={holdBars}
                min={1}
                max={250}
                step={1}
                onCommit={(v) => {
                  setHoldBars(Math.round(v));
                }}
              />
            )}
            {trigger === 'rearm' && (
              <NumberField
                label="Re-arm after (bars)"
                value={rearmBars}
                min={1}
                max={50}
                step={1}
                onCommit={(v) => {
                  setRearmBars(Math.round(v));
                }}
              />
            )}
            <NumberField
              label="Cooldown (bars)"
              value={cooldown}
              min={0}
              max={500}
              step={1}
              onCommit={(v) => {
                setCooldown(Math.round(v));
              }}
            />
          </div>
        )}
        <FollowUpFields
          value={followUp}
          onChange={setFollowUp}
          watcher
          rows={kind !== 'strategy'}
          states={kind === 'machine'}
          strategy={kind === 'strategy'}
        />
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={telegram ?? notifications.channels.watcher.telegram}
            onChange={(e) => {
              setTelegram(e.target.checked);
            }}
          />
          Send to Telegram
        </label>
        {original?.active === true && (
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={pause}
              onChange={(e) => {
                setPause(e.target.checked);
              }}
            />
            Pause {original.title}, so that only the copy rings
          </label>
        )}
        {held.length > 0 && (
          <p className={form.hint}>On the Watch board, as in the original: {held.join('; ')}.</p>
        )}
        <p className={form.hint}>
          Checked when each {interval} bar closes on each symbol, while ChartLab runs.{' '}
          {kind === 'machine'
            ? 'It fires on entering a state that is marked to ring: a new or resumed watcher works out from the bars so far where it stands, without firing, and a bar that closed while ChartLab was off fires late, marked so.'
            : 'It fires when the rule turns true: a new or resumed watcher takes the bars so far without firing, and a bar that closed while ChartLab was off fires once, marked late. Held for 3 bars, it fires on the third bar in a row the rule is true.'}{' '}
          {research
            ? `The research universe is checked once after each NYSE session, from ${notifications.research_at} (Settings › Notifications, in Settings › Dates’ zone), once its members have the session’s bar; it needs Sectors › Universe › Load.`
            : daily
              ? 'The fields are the daily bar’s.'
              : 'On bars other than 1D the fields are left out but the price (the bar’s close).'}{' '}
          A matched rule, not advice.
        </p>
        {error !== null && (
          <p className={form.error} role="alert">
            {error}
          </p>
        )}
        <div className={confirm.actions}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={busy}>
            Create watcher
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
