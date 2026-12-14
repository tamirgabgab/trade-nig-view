import { useRef, useState } from 'react';

import { INTERVALS as BAR_INTERVALS, isIntraday } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import {
  loadStudy,
  runEventStudy,
  useSavedStudies,
  useStudyActions,
  type EventStudyRequest,
  type StudyResult,
} from '../api/eventResearch.ts';
import { HIGHER_INTERVALS, useIndicatorList } from '../api/indicators.ts';
import { isStopped, type JobProgress } from '../api/jobs.ts';
import { useScreenFields } from '../api/screens.ts';
import { TREND_WINDOW, useSectorReturns } from '../api/sectors.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { Button } from '../components/Button.tsx';
import { computedAgo } from '../components/formatClock.ts';
import { format } from '../components/formatNumber.ts';
import { NumberField } from '../components/NumberField.tsx';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import { PlannerProgress } from '../planner/PlannerProgress.tsx';
import { RuleGroups } from '../screener/RuleGroups.tsx';
import {
  fieldOptions,
  fromFilters,
  toFilters,
  UNWATCHABLE,
  withSavedWrittenOut,
  type Group,
} from '../screener/screenDraft.ts';
import { EventResults } from './EventResults.tsx';
import styles from './Research.module.css';

type StudyInterval = EventStudyRequest['interval'];
type EventKind = NonNullable<EventStudyRequest['around']>['kind'];

const SYMBOLS = '\u0000symbols';
const UNIVERSE = '\u0000trading';
const RESEARCH = '\u0000research';
const INTERVALS: StudyInterval[] = ['1D', '1h', '5m'];
const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const EVENTS: [EventKind, string][] = [
  ['earnings', 'Earnings'],
  ['dividend', 'Dividend (ex-date)'],
  ['holiday', 'Market holiday'],
  ['early_close', 'Early close'],
  ['boi_rate', 'Bank of Israel rate decision'],
];
/** Published in advance: a window may start before them (the backend's AHEAD_KINDS). */
const AHEAD: ReadonlySet<EventKind> = new Set(['holiday', 'early_close', 'boi_rate']);

const setKey = (set: EventStudyRequest['set']) =>
  set.kind === 'symbols'
    ? SYMBOLS
    : set.kind === 'universe'
      ? UNIVERSE
      : set.kind === 'research'
        ? RESEARCH
        : (set.watchlist ?? '');
const words = (text: string) =>
  text
    .split(/[\s,]+/)
    .map((s) => s.trim().toUpperCase())
    .filter(Boolean);
const numbers = (text: string) =>
  text
    .split(/[\s,]+/)
    .filter(Boolean)
    .map(Number)
    .filter((n) => Number.isFinite(n));

/** A row of toggles: the picked values, any when none. */
function Toggles({
  legend,
  names,
  first,
  value,
  onChange,
}: {
  legend: string;
  names: readonly string[];
  /** The value of the first name (Monday 1, January 1, hour 0). */
  first: number;
  value: readonly number[];
  onChange: (value: number[]) => void;
}) {
  return (
    <fieldset className={styles.toggles}>
      <legend>{legend}</legend>
      {names.map((name, i) => {
        const n = i + first;
        return (
          <label key={name}>
            <input
              type="checkbox"
              checked={value.includes(n)}
              onChange={(event) => {
                onChange(
                  event.target.checked
                    ? [...value, n].sort((a, b) => a - b)
                    : value.filter((x) => x !== n),
                );
              }}
            />
            {name}
          </label>
        );
      })}
    </fieldset>
  );
}

/**
 * The first research (NT5, ADR 0168): "what happened after X?". X is the rule editor's groups
 * (LP9, NT3's expressions), a time window and a window around a calendar event, together; on a set
 * of symbols; each occurrence's net return at Settings › Quant's horizons, against a baseline and
 * random times, with the FDR over the run's family. A job cached by its inputs; saved by name;
 * Watch this makes it an NT2 watcher with an NT4 follow-up.
 */
export function EventsTab() {
  const zone = useDisplayTimeZone();
  const watchlists = useWatchlists().data ?? [];
  const fields = useScreenFields().data;
  const all = useIndicatorList().data ?? [];
  const sectors = useSectorReturns('total', TREND_WINDOW).data?.groups ?? [];
  const saved = useSavedStudies();
  const { save, remove } = useStudyActions();

  const [title, setTitle] = useState('');
  const [setChoice, setSetChoice] = useState(SYMBOLS);
  const [symbols, setSymbols] = useState('SPY');
  const [interval, setInterval] = useState<StudyInterval>('1D');
  const [groups, setGroups] = useState<Group[]>([]);
  const [weekdays, setWeekdays] = useState<number[]>([]);
  const [months, setMonths] = useState<number[]>([]);
  const [hours, setHours] = useState<number[]>([]);
  const [around, setAround] = useState<EventKind | ''>('');
  const [from, setFrom] = useState(0);
  const [to, setTo] = useState(0);
  const [side, setSide] = useState<EventStudyRequest['side']>('long');
  const [sweepRow, setSweepRow] = useState('');
  const [sweepValues, setSweepValues] = useState('');
  const [name, setName] = useState('');

  const [result, setResult] = useState<StudyResult | null>(null);
  const [progress, setProgress] = useState<JobProgress | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  const research = setChoice === RESEARCH;
  const daily = interval === '1D';
  const options = fieldOptions(fields).filter(
    (f) => f.id !== 'age_days' && (daily || f.id === 'price'),
  );
  const indicators = all.filter(
    (i) => !UNWATCHABLE.has(i.id) && (isIntraday(interval) || !i.intradayOnly),
  );
  const longer = research
    ? []
    : HIGHER_INTERVALS.filter((h) => BAR_INTERVALS.indexOf(h) > BAR_INTERVALS.indexOf(interval));
  // The rows a sweep may vary: those with a number on their right, as the API numbers them.
  const sweepable = (toFilters(groups).groups ?? []).flatMap((g, gi) =>
    g.rows.flatMap((r, ri) =>
      r.right?.value == null ? [] : [{ key: `${String(gi)}:${String(ri)}`, value: r.right.value }],
    ),
  );

  const request = async (): Promise<EventStudyRequest> => {
    const written = await withSavedWrittenOut(groups, interval);
    const [group, row] = sweepRow.split(':').map(Number);
    const values = numbers(sweepValues);
    return {
      title: title.trim() || 'Event study',
      set:
        setChoice === SYMBOLS
          ? { kind: 'symbols', symbols: words(symbols) }
          : setChoice === UNIVERSE
            ? { kind: 'universe' }
            : research
              ? { kind: 'research' }
              : { kind: 'watchlist', watchlist: setChoice },
      interval,
      filters: toFilters(written),
      window: { weekdays, months, hours: daily ? [] : hours },
      around: around === '' ? null : { kind: around, start: from, end: to },
      side,
      horizons: null,
      sweep:
        !sweepable.some((r) => r.key === sweepRow) || group === undefined || row === undefined
          ? null
          : { group, row, values },
      regime: true,
    };
  };

  const run = async () => {
    if (controller.current !== null) return;
    const next = new AbortController();
    controller.current = next;
    setRunning(true);
    setError(null);
    setProgress(null);
    try {
      setResult(
        await runEventStudy(await request(), { signal: next.signal, onProgress: setProgress }),
      );
    } catch (cause) {
      if (!isStopped(cause)) setError(errorText(cause));
    } finally {
      controller.current = null;
      setRunning(false);
    }
  };
  /** A saved study: its answer, and its question back in the form. */
  const openSaved = async (saved: string) => {
    setError(null);
    try {
      const got = await loadStudy(saved);
      const q = got.request;
      setResult(got);
      setName(saved);
      setTitle(q.title);
      setSetChoice(setKey(q.set));
      if (q.set.kind === 'symbols') setSymbols((q.set.symbols ?? []).join(', '));
      setInterval(q.interval);
      setGroups(q.filters === undefined ? [] : fromFilters(q.filters));
      setWeekdays(q.window?.weekdays ?? []);
      setMonths(q.window?.months ?? []);
      setHours(q.window?.hours ?? []);
      setAround(q.around?.kind ?? '');
      setFrom(q.around?.start ?? 0);
      setTo(q.around?.end ?? 0);
      setSide(q.side);
      setSweepRow(q.sweep == null ? '' : `${String(q.sweep.group)}:${String(q.sweep.row)}`);
      setSweepValues(q.sweep == null ? '' : q.sweep.values.join(', '));
    } catch (cause) {
      setError(errorText(cause));
    }
  };

  return (
    <div className={styles.page}>
      <div className={styles.bar}>
        <label className={styles.field}>
          Title
          <input
            value={title}
            maxLength={200}
            placeholder="Event study"
            onChange={(event) => {
              setTitle(event.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Set
          <select
            value={setChoice}
            onChange={(event) => {
              setSetChoice(event.target.value);
              if (event.target.value === RESEARCH) setInterval('1D');
            }}
          >
            <option value={SYMBOLS}>Symbols</option>
            <option value={UNIVERSE}>The trading universe</option>
            <option value={RESEARCH}>The research universe (daily)</option>
            {watchlists.map((w) => (
              <option key={w.name} value={w.name}>
                Watchlist: {w.name}
              </option>
            ))}
          </select>
        </label>
        {setChoice === SYMBOLS && (
          <>
            <label className={styles.field}>
              Symbols
              <input
                value={symbols}
                onChange={(event) => {
                  setSymbols(event.target.value);
                }}
              />
            </label>
            <label className={styles.field}>
              Fill from a group
              <select
                value=""
                onChange={(event) => {
                  const g = sectors.find((x) => x.name === event.target.value);
                  if (g !== undefined) setSymbols(g.members.map((m) => m.symbol).join(', '));
                }}
              >
                <option value="">Choose a group</option>
                {sectors.map((g) => (
                  <option key={g.name} value={g.name}>
                    {g.name}
                  </option>
                ))}
              </select>
            </label>
          </>
        )}
        <label className={styles.field}>
          Bars
          <select
            value={interval}
            onChange={(event) => {
              setInterval(event.target.value as StudyInterval);
            }}
          >
            {INTERVALS.map((i) => (
              <option key={i} value={i} disabled={research && i !== '1D'}>
                {i}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Side
          <select
            value={side}
            onChange={(event) => {
              setSide(event.target.value as EventStudyRequest['side']);
            }}
          >
            <option value="long">Long</option>
            <option value="short">Short</option>
          </select>
        </label>
      </div>

      <h3 className={styles.subhead}>X: the condition</h3>
      {groups.length === 0 && (
        <p className={styles.note}>No condition: X is the time window and the event below.</p>
      )}
      <RuleGroups
        groups={groups}
        onChange={(next) => {
          setGroups(next);
          setSweepRow(''); // its row may have moved or gone
          setError(null);
        }}
        indicators={indicators}
        intervals={longer}
        fields={options}
        own={`${interval} bars`}
        interval={interval}
      />

      <h3 className={styles.subhead}>The time window</h3>
      <Toggles
        legend="Weekdays"
        names={WEEKDAYS}
        first={1}
        value={weekdays}
        onChange={setWeekdays}
      />
      <Toggles legend="Months" names={MONTHS} first={1} value={months} onChange={setMonths} />
      {!daily && (
        <Toggles
          legend="Hours (the exchange's time)"
          names={Array.from({ length: 24 }, (_, h) => format(h, 'count'))}
          first={0}
          value={hours}
          onChange={setHours}
        />
      )}

      <div className={styles.bar}>
        <label className={styles.field}>
          Around an event
          <select
            value={around}
            onChange={(event) => {
              const kind = event.target.value as EventKind | '';
              setAround(kind);
              if (kind !== '' && !AHEAD.has(kind)) {
                setFrom((f) => Math.max(f, 0));
                setTo((t) => Math.max(t, 0));
              }
            }}
          >
            <option value="">None</option>
            {EVENTS.map(([kind, label]) => (
              <option key={kind} value={kind}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {around !== '' && (
          <>
            <NumberField
              label="From bar"
              value={from}
              min={AHEAD.has(around) ? -20 : 0}
              max={20}
              step={1}
              kind="count"
              onCommit={(n) => {
                setFrom(n);
                setTo((t) => Math.max(t, n));
              }}
            />
            <NumberField
              label="To bar"
              value={to}
              min={AHEAD.has(around) ? -20 : 0}
              max={20}
              step={1}
              kind="count"
              onCommit={(n) => {
                setTo(n);
                setFrom((f) => Math.min(f, n));
              }}
            />
          </>
        )}
      </div>
      {around !== '' && (
        <p className={styles.note}>
          Bar 0 is the first bar that closes after the event was known
          {AHEAD.has(around)
            ? '; this one is published in advance, so a window may start before it.'
            : '.'}
        </p>
      )}

      {sweepable.length > 0 && (
        <div className={styles.bar}>
          <label className={styles.field}>
            Sweep
            <select
              value={sweepRow}
              onChange={(event) => {
                setSweepRow(event.target.value);
              }}
            >
              <option value="">No sweep</option>
              {sweepable.map((r) => {
                const [g = '', row = ''] = r.key.split(':');
                return (
                  <option key={r.key} value={r.key}>
                    {`Group ${format(Number(g) + 1, 'count')}, row ${format(Number(row) + 1, 'count')} (${format(r.value, 'number')})`}
                  </option>
                );
              })}
            </select>
          </label>
          {sweepRow !== '' && (
            <label className={styles.field}>
              Values
              <input
                value={sweepValues}
                placeholder="30, 40, 50"
                onChange={(event) => {
                  setSweepValues(event.target.value);
                }}
              />
            </label>
          )}
        </div>
      )}

      <div className={styles.bar}>
        <Button
          variant="primary"
          onClick={() => {
            void run();
          }}
          disabled={running}
        >
          Run the study
        </Button>
        <span className={styles.note}>
          The horizons and the least occurrences are Settings › Quant’s; the costs are the
          backtests’.
        </span>
      </div>
      {running && (
        <PlannerProgress
          label="Event study"
          progress={progress}
          onCancel={() => {
            controller.current?.abort();
          }}
        />
      )}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      <div className={styles.bar}>
        <label className={styles.field}>
          Save as
          <input
            value={name}
            maxLength={100}
            onChange={(event) => {
              setName(event.target.value);
            }}
          />
        </label>
        <Button
          onClick={() => {
            if (result !== null && name.trim() !== '')
              save.mutate({ name: name.trim(), id: result.id });
          }}
          disabled={result === null || name.trim() === '' || save.isPending}
        >
          Save the study
        </Button>
        {(saved.data ?? []).length > 0 && (
          <label className={styles.field}>
            Saved studies
            <select
              value=""
              onChange={(event) => {
                if (event.target.value !== '') void openSaved(event.target.value);
              }}
            >
              <option value="">Open a saved study</option>
              {(saved.data ?? []).map((s) => (
                <option key={s.name} value={s.name}>
                  {`${s.name}: ${s.title}, ${computedAgo(s.computed_at, zone)}`}
                </option>
              ))}
            </select>
          </label>
        )}
        {name.trim() !== '' && (saved.data ?? []).some((s) => s.name === name.trim()) && (
          <Button
            onClick={() => {
              remove.mutate(name.trim());
            }}
            disabled={remove.isPending}
          >
            Delete the saved study
          </Button>
        )}
      </div>
      {(save.isError || remove.isError) && (
        <p className={styles.error} role="alert">
          {errorText(save.error ?? remove.error)}
        </p>
      )}

      {result !== null && <EventResults key={result.id} result={result} />}
    </div>
  );
}
