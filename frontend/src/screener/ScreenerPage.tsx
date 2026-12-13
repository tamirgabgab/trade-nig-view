import { Plus, X } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { ApiError, errorText } from '../api/client.ts';
import { useIndicatorList } from '../api/indicators.ts';
import {
  deleteScreen,
  fetchScreens,
  importScreens,
  renameScreen,
  runScreen,
  saveScreen,
  SCREENS_KEY,
  useScreenFields,
  useScreens,
  type SavedScreen,
  type ScreenResult,
  type ScreenSource,
} from '../api/screens.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { Button } from '../components/Button.tsx';
import { format } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import type { FieldOption } from '../components/OperandPicker.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { RuleRow } from '../components/RuleRow.tsx';
import { useWatchlistEditor } from '../components/useWatchlistEditor.ts';
import { addSymbol } from '../components/watchlistEdit.ts';
import planner from '../planner/Planner.module.css';
import { useChartStore } from '../store/chartStore.ts';
import { useJobStore } from '../store/jobStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import {
  fromFilters,
  newGroup,
  newRow,
  toFilters,
  type Group,
  type GroupOp,
} from './screenDraft.ts';
import { ScreenResults } from './ScreenResults.tsx';
import styles from './Screener.module.css';

const UNIVERSE = '\u0000trading';
const NEW = '';
const OPS: { op: GroupOp; label: string }[] = [
  { op: 'and', label: 'all of these (AND)' },
  { op: 'or', label: 'any of these (OR)' },
  { op: 'xor', label: 'an odd number of these (XOR)' },
];
/** The longer intervals a screen's indicator may read (its bars are daily). */
const LONGER = ['1W', '1M'];

const sourceKey = (s: ScreenSource) => (s.universe === 'trading' ? UNIVERSE : (s.watchlist ?? ''));
const sourceOf = (key: string): ScreenSource =>
  key === UNIVERSE ? { universe: 'trading' } : { watchlist: key };

function openOnChart(symbol: string) {
  const chart = useChartStore.getState();
  chart.setSymbol(symbol);
  chart.setInterval('1D');
  useUiStore.getState().setView('chart');
}

/**
 * The free screener (LP9, ADR 0161): groups of rows (field, operator, value or another field;
 * each group's rows joined by AND, OR or XOR, every group needed) run on a watchlist or the
 * trading universe, on each symbol's last closed daily bar, as a background job (Stop keeps what
 * it reached). Screens are saved by name with their last result; information, not advice.
 */
export function ScreenerPage({ className }: { className: string | undefined }) {
  const client = useQueryClient();
  const ui = useUiStore.getState;
  const fields = useScreenFields().data;
  const indicators = (useIndicatorList().data ?? []).filter(
    // What the backend refuses on a daily screen (`blocked`): none of its values is honest there.
    (i) => !i.intradayOnly && i.id !== 'pivots',
  );
  const saved = useScreens().data ?? [];
  const watchlists = useWatchlists().data ?? [];
  const editor = useWatchlistEditor();
  const [groups, setGroups] = useState<Group[]>([newGroup()]);
  const [source, setSource] = useState<ScreenSource>({ universe: 'trading' });
  const [loaded, setLoaded] = useState<SavedScreen | null>(null);
  const [name, setName] = useState('');
  const [result, setResult] = useState<ScreenResult | null>(null);
  // The saved screen the result is of (in its files' names); null: a draft's run.
  const [resultOf, setResultOf] = useState<string | null>(null);
  const [pct, setPct] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stop = useRef<AbortController | null>(null);
  const running = pct !== null;

  const options: FieldOption[] = (fields?.fields ?? []).map((f) => ({
    id: f.id,
    label: f.label,
    ...(f.id === 'regime' ? { names: fields?.regimes ?? [], first: -1 } : {}),
    ...(f.id === 'sector' ? { names: fields?.sectors ?? [], first: 0 } : {}),
  }));
  const body = () => ({ filters: toFilters(groups), source });
  const refresh = (list: SavedScreen[]) => {
    client.setQueryData(SCREENS_KEY, list);
  };
  const failed = (e: unknown) => {
    setError(
      e instanceof ApiError && e.status === 409
        ? 'It was changed meanwhile (another window): pick it again to see that version.'
        : errorText(e),
    );
    void client.invalidateQueries({ queryKey: SCREENS_KEY });
  };

  const load = (screen: SavedScreen | null) => {
    setLoaded(screen);
    setName(screen?.name ?? '');
    setGroups(screen === null ? [newGroup()] : fromFilters(screen.filters));
    setSource(screen?.source ?? { universe: 'trading' });
    setResult(screen?.result ?? null);
    setResultOf(screen?.name ?? null);
    setError(null);
  };

  const run = () => {
    const controller = new AbortController();
    stop.current = controller;
    setPct(0);
    setError(null);
    const jobs = useJobStore.getState();
    const track = (done: number | null, left: number | null) => {
      jobs.track({
        id: 'screener',
        label: 'Screener',
        pct: done,
        left,
        show: () => {
          ui().setView('screener');
        },
        here: () => ui().view === 'screener',
      });
    };
    track(null, null);
    const target = loaded !== null && loaded.name === name ? name : null;
    runScreen(
      { ...body(), name: target },
      {
        signal: controller.signal,
        onProgress: (p) => {
          setPct(p.donePct);
          track(p.donePct, p.leftSeconds);
        },
      },
    )
      .then(
        (r) => {
          setResult(r);
          setResultOf(target);
          jobs.end('screener', `Screener: ${format(r.rows.length, 'count')} symbols pass`);
          if (target !== null) void client.invalidateQueries({ queryKey: SCREENS_KEY });
        },
        (e: unknown) => {
          setError(errorText(e));
          jobs.end('screener', null);
        },
      )
      .finally(() => {
        setPct(null);
        stop.current = null;
      });
  };

  const save = async () => {
    const trimmed = name.trim();
    if (trimmed === '') {
      setError('Name the screen first.');
      return;
    }
    const before = saved.find((s) => s.name === trimmed);
    try {
      const doc = await saveScreen(trimmed, before?.revision ?? 0, body());
      setLoaded(doc);
      setName(doc.name);
      refresh(await fetchScreens());
      ui().showToast(
        before === undefined ? `Saved ${doc.name}.` : `Replaced ${doc.name}.`,
        before === undefined
          ? undefined
          : () => {
              void importScreens([before]).then(refresh, failed);
            },
      );
    } catch (e) {
      failed(e);
    }
  };

  const rename = async () => {
    if (loaded === null) return;
    const to = name.trim();
    if (to !== loaded.name && saved.some((s) => s.name === to)) {
      setError(`A screen named “${to}” already exists.`); // not "changed meanwhile" (a 409 too)
      return;
    }
    try {
      const doc = await renameScreen(loaded.name, to, loaded.revision);
      setLoaded(doc);
      if (resultOf === loaded.name) setResultOf(doc.name); // a rename carries the result
      refresh(await fetchScreens()); // in the server's order, by name
      ui().showToast(`Renamed ${loaded.name} to ${doc.name}.`);
    } catch (e) {
      failed(e);
      // Taken in another window since the list was read: the server says so (a 409 too).
      if (e instanceof ApiError && e.message.endsWith('already exists')) {
        setError(`A screen named “${to}” already exists.`);
      }
    }
  };

  const remove = async () => {
    if (loaded === null) return;
    const gone = loaded;
    try {
      await deleteScreen(gone.name, gone.revision);
      refresh(saved.filter((s) => s.name !== gone.name));
      load(null);
      ui().showToast(`Deleted ${gone.name}.`, () => {
        void importScreens([gone]).then(refresh, failed);
      });
    } catch (e) {
      failed(e);
    }
  };

  const setGroup = (g: number, next: Group | null) => {
    setGroups(groups.flatMap((x, i) => (i !== g ? [x] : next === null ? [] : [next])));
  };

  const actions = (
    <>
      <label className={styles.field}>
        Saved
        <select
          aria-label="Saved screens"
          value={loaded?.name ?? NEW}
          onChange={(e) => {
            load(saved.find((s) => s.name === e.target.value) ?? null);
          }}
        >
          <option value={NEW}>New screen</option>
          {saved.map((s) => (
            <option key={s.name} value={s.name}>
              {s.name}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        Name
        <input
          aria-label="Screen name"
          value={name}
          maxLength={60}
          onChange={(e) => {
            setName(e.target.value);
          }}
        />
      </label>
      <Button onClick={() => void save()}>Save screen</Button>
      <Button
        disabled={loaded === null || name.trim() === '' || name.trim() === loaded.name}
        onClick={() => void rename()}
      >
        Rename
      </Button>
      <Button variant="danger" disabled={loaded === null} onClick={() => void remove()}>
        Delete
      </Button>
      {running ? (
        <Button
          variant="primary"
          onClick={() => {
            stop.current?.abort();
          }}
        >
          Stop ({format(pct, 'count')}%)
        </Button>
      ) : (
        <Button variant="primary" onClick={run}>
          Run screen
        </Button>
      )}
    </>
  );

  return (
    <section className={[planner.shell, className].join(' ')} aria-label="Screener">
      <PageHeader title="Screener" actions={actions} guide="guide-chart#the-screener" />
      <div className={styles.page}>
        <div className={styles.bar}>
          <label className={styles.field}>
            Screen
            <select
              aria-label="Screen source"
              value={sourceKey(source)}
              onChange={(e) => {
                setSource(sourceOf(e.target.value));
              }}
            >
              <option value={UNIVERSE}>The trading universe</option>
              {source.watchlist != null && !watchlists.some((w) => w.name === source.watchlist) && (
                <option value={source.watchlist}>Watchlist: {source.watchlist} (missing)</option>
              )}
              {watchlists.map((w) => (
                <option key={w.name} value={w.name}>
                  Watchlist: {w.name}
                </option>
              ))}
            </select>
          </label>
          <span className={planner.note}>
            On each symbol&apos;s last closed daily bar. Every group must pass.
          </span>
        </div>
        {groups.map((group, g) => (
          <div key={g}>
            {g > 0 && <p className={styles.and}>and</p>}
            <fieldset className={styles.group} aria-label={`Group ${String(g + 1)}`}>
              <div className={styles.groupHead}>
                <label className={styles.field}>
                  Group {g + 1}: pass when
                  <select
                    aria-label={`Group ${String(g + 1)} operator`}
                    value={group.op}
                    onChange={(e) => {
                      setGroup(g, { ...group, op: e.target.value as GroupOp });
                    }}
                  >
                    {OPS.map((o) => (
                      <option key={o.op} value={o.op}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </label>
                <IconButton
                  label={`Remove group ${String(g + 1)}`}
                  icon={<X size={14} />}
                  onClick={() => {
                    setGroup(g, null);
                  }}
                />
              </div>
              {group.rows.map((row, r) => (
                <RuleRow
                  key={r}
                  row={row}
                  label={`Row ${String(g + 1)}.${String(r + 1)}`}
                  indicators={indicators}
                  intervals={LONGER}
                  fields={options}
                  own="daily bars"
                  onChange={(next) => {
                    setGroup(g, { ...group, rows: group.rows.map((x, i) => (i === r ? next : x)) });
                  }}
                  onRemove={() => {
                    const rows = group.rows.filter((_, i) => i !== r);
                    setGroup(g, rows.length === 0 ? null : { ...group, rows });
                  }}
                />
              ))}
              <Button
                size="sm"
                onClick={() => {
                  setGroup(g, { ...group, rows: [...group.rows, newRow()] });
                }}
              >
                <Plus size={14} /> Add row
              </Button>
            </fieldset>
          </div>
        ))}
        <Button
          onClick={() => {
            setGroups([...groups, newGroup()]);
          }}
        >
          <Plus size={14} /> Add group
        </Button>
        {error !== null && (
          <p className={planner.error} role="alert">
            {error}
          </p>
        )}
        {result !== null && (
          <ScreenResults
            result={result}
            screen={resultOf}
            watchlist={editor.active?.name ?? null}
            onOpen={openOnChart}
            onAdd={(symbols) => {
              const list = editor.active;
              if (list === undefined) return;
              const had = new Set(list.sections.flatMap((x) => x.symbols));
              const added = symbols.filter((x) => !had.has(x));
              editor.edit((sections) => added.reduce(addSymbol, [...sections]));
              ui().showToast(
                `Added ${format(added.length, 'count')} symbols to ${list.name}` +
                  (added.length < symbols.length
                    ? ` (${format(symbols.length - added.length, 'count')} were in it).`
                    : '.'),
              );
            }}
          />
        )}
      </div>
    </section>
  );
}
