import { useQueryClient } from '@tanstack/react-query';
import { Ellipsis } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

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
import { ActionMenu } from '../components/ActionMenu.tsx';
import menuStyles from '../components/ActionMenu.module.css';
import { Button } from '../components/Button.tsx';
import { format } from '../components/formatNumber.ts';
import { IconButton } from '../components/IconButton.tsx';
import { PageHeader } from '../components/PageHeader.tsx';
import { useMenuButton } from '../components/useMenuButton.ts';
import { useWatchlistEditor } from '../components/useWatchlistEditor.ts';
import { addSymbol } from '../components/watchlistEdit.ts';
import planner from '../planner/Planner.module.css';
import { useChartStore } from '../store/chartStore.ts';
import { useJobStore } from '../store/jobStore.ts';
import { useScreenerDraft } from '../store/screenerDraftStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { READY_SCREENS } from './readyScreens.ts';
import { RuleGroups } from './RuleGroups.tsx';
import {
  fieldOptions,
  fromFilters,
  newGroup,
  toFilters,
  withSavedWrittenOut,
} from './screenDraft.ts';
import { ScreenResults } from './ScreenResults.tsx';
import styles from './Screener.module.css';

const UNIVERSE = '\u0000trading';
const NEW = '';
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
 * it reached). Start from fills the rows of a ready-made screen (UI2). Screens are saved by name
 * with their last result; information, not advice.
 * Watch this screen (NT2) opens Create watcher on its groups and symbols.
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
  const { groups, setGroups, source, setSource, loads } = useScreenerDraft();
  const [loaded, setLoaded] = useState<SavedScreen | null>(null);
  const [name, setName] = useState('');
  const [result, setResult] = useState<ScreenResult | null>(null);
  // The saved screen the result is of (in its files' names); null: a draft's run.
  const [resultOf, setResultOf] = useState<string | null>(null);
  const [pct, setPct] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  // A draft loaded from outside (a chat proposal, its Undo): no saved screen, no result.
  const [seenLoads, setSeenLoads] = useState(loads);
  if (seenLoads !== loads) {
    setSeenLoads(loads);
    setLoaded(null);
    setName('');
    setResult(null);
    setResultOf(null);
    setError(null);
  }
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const stop = useRef<AbortController | null>(null);
  const running = pct !== null;
  // Rows loaded from outside stop the run of the rows before them (its result is not theirs).
  useEffect(() => {
    stop.current?.abort();
  }, [loads]);

  const options = fieldOptions(fields);
  // The expressions' `$name`s written out: a screen stores the full text (NT3).
  const filters = async () => toFilters(await withSavedWrittenOut(groups, '1D'));
  const body = async () => ({ filters: await filters(), source });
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
    const at = loads; // rows loaded from outside meanwhile (XY10): this run is not theirs
    const theirs = () => useScreenerDraft.getState().loads === at;
    body()
      .then((b) =>
        runScreen(
          { ...b, name: target },
          {
            signal: controller.signal,
            onProgress: (p) => {
              setPct(p.donePct);
              track(p.donePct, p.leftSeconds);
            },
          },
        ),
      )
      .then(
        (r) => {
          if (theirs()) {
            setResult(r);
            setResultOf(target);
          }
          const passed = `Screener: ${format(r.rows.length, 'count')} symbols pass`;
          jobs.end('screener', theirs() ? passed : null);
          if (target !== null) void client.invalidateQueries({ queryKey: SCREENS_KEY });
        },
        (e: unknown) => {
          if (theirs()) setError(errorText(e));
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
      const doc = await saveScreen(trimmed, before?.revision ?? 0, await body());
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

  const typed = name.trim();
  const renames = loaded !== null && typed !== '' && typed !== loaded.name;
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
      <div ref={wrapperRef} className={menuStyles.wrapper}>
        <IconButton
          label="Saved screen actions"
          tooltip="Rename or delete the saved screen"
          icon={<Ellipsis size={18} />}
          tooltipSide="bottom-end"
          aria-haspopup="menu"
          aria-expanded={open}
          aria-controls={open ? menuId : undefined}
          pressed={open}
          onClick={() => {
            setOpen(!open);
          }}
        />
        {menu.shown && (
          <ActionMenu
            key={menu.key}
            id={menuId}
            label="Saved screen actions"
            attrs={menu.attrs}
            anchor={wrapperRef}
            // Leftwards: a long name of a screen stays in the window.
            style={{ left: 'auto', right: 0 }}
            onClose={close}
            items={[
              {
                label: renames ? `Rename to “${typed}”` : 'Rename',
                disabled: !renames,
                onSelect: () => void rename(),
              },
              {
                label: loaded === null ? 'Delete' : `Delete “${loaded.name}”`,
                disabled: loaded === null,
                onSelect: () => void remove(),
              },
            ]}
          />
        )}
      </div>
      <Button
        title="A watcher of these groups on the same symbols: told when a symbol starts to pass"
        onClick={() => {
          filters().then(
            (f) => {
              ui().openWatcher({
                title: name.trim() || 'Screen',
                filters: f,
                scope:
                  source.universe === 'trading'
                    ? { universe: 'trading' }
                    : { watchlist: source.watchlist ?? null },
              });
            },
            (e: unknown) => {
              setError(errorText(e));
            },
          );
        }}
      >
        Watch this screen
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
        <div className={styles.bar} role="group" aria-label="Start from">
          <span>Start from</span>
          {READY_SCREENS.map((ready) => (
            <Button
              key={ready.name}
              size="sm"
              title={ready.about}
              onClick={() => {
                const { load: put } = useScreenerDraft.getState();
                put(ready.groups, source);
                ui().showToast(`Filled in ${ready.name}.`, () => {
                  put(groups, source);
                });
              }}
            >
              {ready.name}
            </Button>
          ))}
        </div>
        <RuleGroups
          groups={groups}
          onChange={setGroups}
          indicators={indicators}
          intervals={LONGER}
          fields={options}
          own="daily bars"
          interval="1D"
        />
        {error !== null && (
          <p className={planner.error} role="alert">
            {error}
          </p>
        )}
        {result !== null && (
          <ScreenResults
            result={result}
            screen={resultOf}
            watchlist={editor.readOnly ? null : (editor.active?.name ?? null)}
            onOpen={openOnChart}
            onAdd={(symbols) => {
              const list = editor.active;
              if (list === undefined || editor.readOnly) return;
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
