import { useQueryClient } from '@tanstack/react-query';
import { useLayoutEffect, useRef, useState } from 'react';
import { flushSync } from 'react-dom';

import type { AppSettings } from '../api/settings.ts';
import {
  fetchTemplates,
  fileTemplates,
  importTemplates,
  namedDoc,
  TEMPLATES_KEY,
  type NamedTemplate,
} from '../api/templates.ts';
import {
  fetchScreens,
  fileScreens,
  importScreens,
  namedScreens,
  SCREENS_KEY,
  type NamedScreen,
} from '../api/screens.ts';
import {
  appDefaults,
  currentDocument,
  importSettings,
  setDocument,
} from '../store/settingsSync.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { getPath, setPath } from '../store/plannerFollow.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useThemeStore } from '../store/themeStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { errorText } from '../api/client.ts';
import { format } from './formatNumber.ts';
import { askFirst } from './askFirst.ts';
import { AboutSettings } from './AboutSettings.tsx';
import { AgentsSettings } from './AgentsSettings.tsx';
import { AppearanceSettings } from './AppearanceSettings.tsx';
import { BacktestsSettings } from './BacktestsSettings.tsx';
import { Button } from './Button.tsx';
import { CalculationsSettings } from './CalculationsSettings.tsx';
import { ClaudeSettings } from './ClaudeSettings.tsx';
import { ChartSettings } from './ChartSettings.tsx';
import { CurrencySettings } from './CurrencySettings.tsx';
import { DataSettings } from './DataSettings.tsx';
import { DayTradingSettings } from './DayTradingSettings.tsx';
import { DatesSettings } from './DatesSettings.tsx';
import { plain } from './commands.ts';
import { sayFullNumbers } from './csv.ts';
import { downloadBlob } from './downloadBlob.ts';
import { GeneralSettings } from './GeneralSettings.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { ModalShell } from './ModalShell.tsx';
import { MyDefaultsSettings } from './MyDefaultsSettings.tsx';
import { IndicatorsDrawingsSettings } from './IndicatorsDrawingsSettings.tsx';
import { MarketDataSettings } from './MarketDataSettings.tsx';
import { NotificationsSettings } from './NotificationsSettings.tsx';
import { NumbersSettings } from './NumbersSettings.tsx';
import { PhoneSettings } from './PhoneSettings.tsx';
import { PlannerSettings } from './PlannerSettings.tsx';
import { EquitySettings } from './EquitySettings.tsx';
import styles from './SettingsDialog.module.css';
import { differs, HEADINGS, INDEX, SECTIONS, type Entry, type Section } from './settingsIndex.ts';
import { tabPanel } from './tabPanel.ts';
import { PrivacySettings } from './PrivacySettings.tsx';
import { PortfolioSettings } from './PortfolioSettings.tsx';
import { QuantSettings } from './QuantSettings.tsx';
import { StorageSettings } from './StorageSettings.tsx';
import { TaxSettings } from './TaxSettings.tsx';
import { Tabs } from './Tabs.tsx';
import { usePresence } from './usePresence.ts';

/** The guide's heading anchor where it differs from the section id. */
const GUIDE_ANCHORS: Partial<Record<Section, string>> = {
  dates: 'dates-time',
  tools: 'indicators-drawings',
  privacy: 'keys-privacy',
};

/** The sections Reset section and Reset all put back (my defaults keep their own Delete; the
 *  tools keep their favourites and recent indicators, DEF10). */
const RESETTABLE = [
  'general',
  'appearance',
  'chart',
  'numbers',
  'dates',
  'currency',
  'day_trading',
  'market_data',
  'storage',
  'calculations',
  'backtests',
  'quant',
  'planner',
  'equity',
  'portfolio',
  'tax',
  'agents',
  'claude',
  'notifications',
  'tools',
  'privacy',
] as const;

/** Settings › Tax shows the Planner's and the Portfolio's tax choices. */
const TAX = INDEX.flatMap(([, section, ...paths]) => (section === 'tax' ? paths : []));

/** `doc` with `paths` as `from` has them. */
const withPaths = (doc: AppSettings, paths: readonly string[], from: AppSettings): AppSettings =>
  paths.reduce((next, path) => setPath(next, path, getPath(from, path)), doc);

/** "3 settings here differ from the app's defaults." */
const differText = (n: number, where = ''): string =>
  n === 1
    ? `1 setting${where} differs from the app’s defaults.`
    : `${format(n, 'count')} settings${where} differ from the app’s defaults.`;

/** The settings file, and (LP6) the templates and (LP9) the saved screens beside them when there
 *  are any to read. */
function download(
  settings: AppSettings,
  templates: readonly NamedTemplate[] | null,
  screens: readonly NamedScreen[] | null,
) {
  const file = {
    app: 'ChartLab settings',
    schema_version: 8,
    settings,
    ...(templates === null ? {} : { templates: namedDoc(templates) }),
    ...(screens === null || screens.length === 0 ? {} : { screens }),
  };
  downloadBlob(
    new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' }),
    'chartlab-settings.json',
  );
  sayFullNumbers();
}

/**
 * Settings (the gear, DEF0, ADR 0119): the sections in a list, a search over every setting,
 * Reset section and Reset all (with Undo), and the settings exported to or imported from a JSON
 * file. Every change applies at once and is saved to `app.db` (`settingsSync`). A dot marks a
 * section with a setting that differs from the app's default; Changed only lists those settings,
 * each with its own Reset (FL1, ADR 0245).
 */
export function SettingsDialog() {
  const open = useUiStore((s) => s.modal === 'settings');
  const closeModal = useUiStore((s) => s.closeModal);
  const showToast = useUiStore((s) => s.showToast);
  const [section, setSection] = useState<Section>('general');
  const [query, setQuery] = useState('');
  const [changedOnly, setChangedOnly] = useState(false);
  const show = (next: Section) => {
    setSection(next);
    setQuery('');
    setChangedOnly(false);
  };
  // It stays mounted when closed: it opens on a section, never on an old search or filter.
  const [wasOpen, setWasOpen] = useState(open);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) show(section);
  }
  // A notification's link (UT4) opens on its section, once per opening.
  const at = useUiStore((s) => (s.modal === 'settings' ? s.settingsSection : null));
  const [taken, setTaken] = useState<string | null>(null);
  if (at !== taken) {
    setTaken(at);
    const found = SECTIONS.find(([id]) => id === at)?.[0];
    if (found) show(found);
  }
  const [importError, setImportError] = useState<string | null>(null);
  const client = useQueryClient();
  const { shown, attrs, key } = usePresence(open ? true : null);
  // More sections below the list's bottom edge (UT1): a thin shadow there says so.
  const navBox = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  const measureMore = () => {
    const list = navBox.current?.firstElementChild;
    if (list) setMore(list.scrollTop + list.clientHeight < list.scrollHeight - 1);
  };
  useLayoutEffect(() => {
    const list = navBox.current?.firstElementChild;
    if (!list) return;
    measureMore();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(measureMore);
    observer.observe(list);
    return () => {
      observer.disconnect();
    };
  }, [shown]);
  // The marks and the counts follow the stores behind the document, only while it is open.
  useSettingsStore((s) => (open ? s : null));
  useThemeStore((s) => (open ? s : null));
  useIndicatorPicks((s) => (open ? s.recentSymbolsKept : null));
  useDrawingStore((s) => (open ? `${s.magnet} ${String(s.stayInDrawing)}` : null));
  const panelBox = useRef<HTMLDivElement>(null);
  const changedBox = useRef<HTMLInputElement>(null);
  if (shown === null) return null;

  const now = currentDocument();
  const app = appDefaults();
  const changed = INDEX.filter(([, , ...paths]) => differs(paths, now, app));
  const here = changed.filter(([, at]) => at === section).length;
  const resettable = RESETTABLE.find((s) => s === section.replace('-', '_'));
  const asked = query.trim();
  const found = (changedOnly ? changed : INDEX).filter(([name]) =>
    plain(name).includes(plain(asked)),
  );
  const listing = changedOnly || asked !== '';
  const names = Object.fromEntries(SECTIONS);
  /** Put `next` in place of the document, with Undo. */
  const apply = (next: AppSettings, message: string) => {
    const before = currentDocument();
    setDocument(next);
    showToast(message, () => {
      // As a reset: an Undo must not show the amounts hidden since.
      const { hide_amounts } = currentDocument().privacy;
      setDocument({ ...before, privacy: { ...before.privacy, hide_amounts } });
    });
  };
  const resetOne = ([name, , ...paths]: Entry, button: HTMLButtonElement) => {
    askFirst({
      title: `Reset ${name}?`,
      message: 'The app’s default comes back; Undo in the next message puts yours back.',
      confirmLabel: 'Reset',
      run: () => {
        const resets = () => [
          ...(panelBox.current?.querySelectorAll<HTMLButtonElement>('[data-reset]') ?? []),
        ];
        const at = resets().indexOf(button);
        // The button goes with its row: the focus moves to the one that took its place.
        flushSync(() => {
          apply(
            withPaths(currentDocument(), paths, appDefaults()),
            `${name} is back to the app’s default.`,
          );
        });
        (resets()[at] ?? resets().at(-1) ?? changedBox.current)?.focus();
      },
    });
  };
  const reset = (parts: readonly (typeof RESETTABLE)[number][], message: string) => {
    const all = parts.length > 1;
    askFirst({
      title: all ? 'Reset every setting?' : `Reset ${names[section] ?? ''}?`,
      message: 'The app’s defaults come back; Undo in the next message puts yours back.',
      confirmLabel: all ? 'Reset all' : 'Reset section',
      run: () => {
        const before = currentDocument();
        const defaults = appDefaults();
        const next = { ...before };
        for (const part of parts) {
          if (part !== 'tax') Object.assign(next, { [part]: defaults[part] });
        }
        next.tools = {
          ...next.tools,
          favourites: before.tools.favourites ?? [],
          recent: before.tools.recent ?? [],
          lanes: before.tools.lanes ?? {}, // the user's own work, as the favourites
        };
        // Not a setting of the dialog's: a reset must not show the amounts (QW5).
        next.privacy = { ...next.privacy, hide_amounts: before.privacy.hide_amounts };
        // The tax choices go back with Tax, and stay when only the Planner or the Portfolio does.
        apply(withPaths(next, TAX, parts.includes('tax') ? defaults : before), message);
      },
    });
  };

  return (
    <ModalShell
      key={key}
      title="Settings"
      attrs={attrs}
      guide={`guide-settings#${GUIDE_ANCHORS[section] ?? section}`}
      className={styles.dialog}
      onClose={() => {
        closeModal('settings');
      }}
    >
      <div className={styles.search}>
        <input
          type="search"
          className={panel.control}
          aria-label="Search settings"
          placeholder="Search settings"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
          }}
        />
        <label className={panel.check}>
          <input
            ref={changedBox}
            type="checkbox"
            checked={changedOnly}
            onChange={(event) => {
              setChangedOnly(event.target.checked);
            }}
          />
          Changed only
        </label>
      </div>
      <div className={styles.layout}>
        <div
          ref={navBox}
          className={styles.sectionsBox}
          data-more={more ? '' : undefined}
          onScrollCapture={measureMore}
        >
          <Tabs
            id="settings"
            label="Settings sections"
            tabs={SECTIONS.map(
              ([id, name]) =>
                [
                  id,
                  changed.some(([, at]) => at === id) ? (
                    <>
                      {name}
                      <span className={styles.changed} aria-hidden="true" />
                    </>
                  ) : (
                    name
                  ),
                ] as const,
            )}
            value={section}
            onChange={show}
            vertical
            className={styles.sections}
            tabClassName={styles.section}
            groups={HEADINGS}
            groupClassName={styles.heading}
          />
        </div>
        {/* The results take the open section's place, so the tab keeps its panel. */}
        <div ref={panelBox} className={styles.body} {...tabPanel('settings', section)}>
          {listing ? (
            found.length === 0 ? (
              <p className={styles.hint}>
                {changedOnly && changed.length === 0
                  ? 'Every setting is at the app’s default.'
                  : `No ${changedOnly ? 'changed ' : ''}setting matches “${asked}”.`}
              </p>
            ) : (
              <>
                {asked === '' && <p className={styles.hint}>{differText(changed.length)}</p>}
                <ul
                  className={styles.results}
                  aria-label={changedOnly ? 'Changed settings' : 'Search results'}
                >
                  {found.map((entry) => {
                    const [name, at] = entry;
                    return (
                      <li key={`${name} ${at}`}>
                        <Button
                          variant="ghost"
                          onClick={() => {
                            show(at);
                          }}
                        >
                          <span>
                            {name} <span className={styles.where}>· {names[at]}</span>
                          </span>
                        </Button>
                        {changed.includes(entry) && (
                          <Button
                            size="sm"
                            data-reset=""
                            aria-label={`Reset ${name}`}
                            onClick={(event) => {
                              resetOne(entry, event.currentTarget);
                            }}
                          >
                            Reset
                          </Button>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </>
            )
          ) : section === 'general' ? (
            <GeneralSettings />
          ) : section === 'appearance' ? (
            <AppearanceSettings />
          ) : section === 'chart' ? (
            <ChartSettings />
          ) : section === 'numbers' ? (
            <NumbersSettings />
          ) : section === 'dates' ? (
            <DatesSettings />
          ) : section === 'currency' ? (
            <CurrencySettings />
          ) : section === 'day-trading' ? (
            <DayTradingSettings />
          ) : section === 'tools' ? (
            <IndicatorsDrawingsSettings />
          ) : section === 'my-defaults' ? (
            <MyDefaultsSettings />
          ) : section === 'market-data' ? (
            <MarketDataSettings />
          ) : section === 'calculations' ? (
            <CalculationsSettings />
          ) : section === 'backtests' ? (
            <BacktestsSettings />
          ) : section === 'planner' ? (
            <PlannerSettings />
          ) : section === 'equity' ? (
            <EquitySettings />
          ) : section === 'agents' ? (
            <AgentsSettings />
          ) : section === 'claude' ? (
            <ClaudeSettings />
          ) : section === 'notifications' ? (
            <NotificationsSettings />
          ) : section === 'quant' ? (
            <QuantSettings />
          ) : section === 'portfolio' ? (
            <PortfolioSettings />
          ) : section === 'tax' ? (
            <TaxSettings />
          ) : section === 'privacy' ? (
            <PrivacySettings />
          ) : section === 'phone' ? (
            <PhoneSettings />
          ) : section === 'storage' ? (
            <>
              <DataSettings />
              <StorageSettings />
            </>
          ) : (
            <AboutSettings />
          )}
          {!listing && resettable !== undefined && (
            <div className={styles.resetSection}>
              <Button
                onClick={() => {
                  reset([resettable], `${names[section] ?? ''} is back to the app’s defaults.`);
                }}
              >
                Reset section
              </Button>
              {here > 0 && <p className={styles.hint}>{differText(here, ' here')}</p>}
            </div>
          )}
        </div>
      </div>
      <div className={styles.footer}>
        {importError !== null && (
          <p className={panel.error} role="alert">
            {importError}
          </p>
        )}
        <Button
          onClick={() => {
            reset(RESETTABLE, 'Every setting is back to the app’s defaults.');
          }}
        >
          Reset all
        </Button>
        <Button
          onClick={() => {
            const settings = currentDocument();
            // LP9: the saved screens beside the templates (without their results); either one
            // that cannot be read is left out of the file, and said.
            const read = <T,>(p: Promise<T>) =>
              p.then(
                (x) => x,
                () => null,
              );
            void Promise.all([
              read(fetchTemplates()),
              read(fetchScreens().then(namedScreens)),
            ]).then(([templates, screens]) => {
              download(settings, templates, screens);
              const missing = [
                ...(templates === null ? ['the templates'] : []),
                ...(screens === null ? ['the saved screens'] : []),
              ];
              if (missing.length > 0) {
                showToast(
                  `Exported the settings; ${missing.join(' and ')} could not be read (is the backend running?).`,
                );
              }
            });
          }}
        >
          Export…
        </Button>
        <label className={panel.secondary}>
          Import…
          <input
            type="file"
            accept="application/json,.json"
            className="visually-hidden"
            aria-label="Import settings from a file"
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = '';
              if (file === undefined) return;
              setImportError(null);
              file
                .text()
                .then(async (text) => {
                  const file = JSON.parse(text) as unknown;
                  await importSettings(file);
                  return (await importedTemplates(file)) + (await importedScreens(file));
                })
                .then(
                  (message) => {
                    showToast(message);
                  },
                  (error: unknown) => {
                    setImportError(
                      error instanceof SyntaxError
                        ? 'That file is not a settings file (not JSON).'
                        : `Could not import: ${error instanceof Error ? error.message : String(error)}`,
                    );
                  },
                );
            }}
          />
        </label>
      </div>
    </ModalShell>
  );

  /** LP6: a file's templates merged by name; a file from before has none. */
  async function importedTemplates(file: unknown): Promise<string> {
    const found = fileTemplates(file);
    if (found === null) return 'Settings imported.';
    const { templates, dropped } = found;
    const left = dropped > 0 ? ` ${format(dropped, 'count')} unreadable left out.` : '';
    try {
      if (templates.length > 0) {
        client.setQueryData(TEMPLATES_KEY, await importTemplates(templates));
      }
    } catch (error) {
      return `Settings imported; the templates were not: ${errorText(error)}`;
    }
    const n = templates.length;
    return `Settings and ${format(n, 'count')} template${n === 1 ? '' : 's'} imported.${left}`;
  }

  /** LP9: a file's saved screens merged by name; a file without them leaves them as they are. */
  async function importedScreens(file: unknown): Promise<string> {
    const found = fileScreens(file);
    if (found === null || found.screens.length === 0) return '';
    try {
      client.setQueryData(SCREENS_KEY, await importScreens(found.screens));
    } catch (error) {
      return ` The screens were not: ${errorText(error)}`;
    }
    const n = found.screens.length;
    const left = found.dropped > 0 ? ` ${format(found.dropped, 'count')} unreadable left out.` : '';
    return ` ${format(n, 'count')} screen${n === 1 ? '' : 's'} imported.${left}`;
  }
}
