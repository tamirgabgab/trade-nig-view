import { effectiveParams, instanceLabel, useIndicatorList } from '../api/indicators.ts';
import { useSymbols } from '../api/market.ts';
import { CHART_TYPES } from '../chart/chartTypes.ts';
import { RANGE_LABEL, RANGES } from '../chart/visibleRange.ts';
import { useShallow } from 'zustand/react/shallow';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { withChart } from '../store/chartLoad.ts';
import { useChartStore } from '../store/chartStore.ts';
import { toggleDemo } from '../store/demoStore.ts';
import { toggleExplainMode, useExplainStore } from '../store/explainStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { replayedSymbol, useReplayStore } from '../store/replayStore.ts';
import { GRIDS, setGrid, setSync, SYNC_KEYS, useWorkspaceStore } from '../store/workspaceStore.ts';
import { GRID_CHOICES, SYNC_LABELS } from './chartGrid.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { toggleAmounts, useSettingsStore } from '../store/settingsStore.ts';
import { isLightTheme, useThemeStore } from '../store/themeStore.ts';
import { useShownTheme } from './useShownTheme.ts';
import { placeCursors } from './useCursors.ts';
import { openFollower } from './openFollower.ts';
import { showOnChart } from './showOnChart.ts';
import { windowAddress, windowRole } from '../store/windowRole.ts';
import { PAGE_PREFIX, showsTab, useUiStore, VIEW_ORDER } from '../store/uiStore.ts';
import { formatRoute, VIEW_NAME } from '../routes.ts';
import type { Command } from './commands.ts';
import { downloadChartBars, zonesOf } from './csvTables.ts';
import { addIndicator, removeIndicator } from './indicatorActions.ts';
import { applyTemplate } from './templateActions.ts';
import { useTemplates } from '../api/templates.ts';
import { INTERVALS, MINUTE_INTERVALS, SECOND_INTERVALS } from './intervals.ts';
import { NARROW_QUERY, useMediaQuery } from './useMediaQuery.ts';
import { useLearnIndex } from '../api/lab.ts';
import { usePaletteFinds } from './usePaletteFinds.ts';

/** Everything the Ctrl+K palette can do and find, built from the current state. */
export function usePaletteCommands(): Command[] {
  // Subscribe only to what the labels show; actions read the stores when they run.
  const chart = useChartStore(
    useShallow((s) => ({
      interval: s.interval,
      chartType: s.chartType,
      scaleMode: s.scaleMode,
      autoScale: s.autoScale,
      adjusted: s.adjusted,
    })),
  );
  const instances = useIndicatorStore((s) => s.instances);
  const grid = useWorkspaceStore((s) => s.grid);
  const sync = useWorkspaceStore((s) => s.sync);
  const watchlist = useUiStore((s) => s.watchlist);
  const sidebarTab = useUiStore((s) => s.sidebarTab);
  const sidebarBelow = useUiStore((s) => s.sidebarBelow);
  const scaleLock = useUiStore((s) => s.scaleLock);
  const learnPages = useLearnIndex().data;
  const act = useChartStore.getState;
  const ui = useUiStore.getState;
  const replayed = useReplayStore(replayedSymbol);
  const theme = useShownTheme();
  const amountsHidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const explaining = useExplainStore((s) => s.mode);
  const toggleTheme = useThemeStore((s) => s.toggleTheme);
  const narrow = useMediaQuery(NARROW_QUERY);
  const symbols = useSymbols().data ?? [];
  const specs = useIndicatorList().data ?? [];
  const templates = useTemplates().data ?? [];
  const finds = usePaletteFinds();

  const commands: Command[] = [];
  for (const instance of instances) {
    const spec = specs.find((s) => s.id === instance.id);
    if (spec === undefined) continue;
    const label = instanceLabel(spec, effectiveParams(spec, instance.params));
    const base = { group: 'On the chart', keywords: spec.name };
    commands.push(
      {
        ...base,
        id: `edit-${instance.uid}`,
        label: `${label}: Edit settings`,
        run: () => {
          ui().openSettings(instance.uid);
        },
      },
      {
        ...base,
        id: `learn-${instance.uid}`,
        label: `${label}: Learn`,
        run: () => {
          ui().openLearn(instance.uid);
        },
      },
      {
        ...base,
        id: `vis-${instance.uid}`,
        label: `${label}: ${instance.visible ? 'Hide' : 'Show'}`,
        run: () => {
          useIndicatorStore.getState().toggleVisible(instance.uid);
        },
      },
      {
        ...base,
        id: `rm-${instance.uid}`,
        label: `${label}: Remove`,
        run: () => {
          removeIndicator(instance.uid, label);
        },
      },
    );
  }
  for (const option of [...SECOND_INTERVALS, ...MINUTE_INTERVALS, ...INTERVALS]) {
    commands.push({
      id: `interval-${option.interval}`,
      group: 'Chart',
      label: `Interval: ${option.label}`,
      hint: chart.interval === option.interval ? 'current' : option.text,
      keywords: 'timeframe',
      run: () => {
        act().setInterval(option.interval);
      },
    });
  }
  for (const type of CHART_TYPES) {
    commands.push({
      id: `type-${type.id}`,
      group: 'Chart',
      label: `Chart type: ${type.label}`,
      hint: chart.chartType === type.id ? 'current' : undefined,
      run: () => {
        act().setChartType(type.id);
      },
    });
  }
  for (const id of GRIDS) {
    commands.push({
      id: `grid-${id}`,
      group: 'Chart',
      label: `Chart grid: ${GRID_CHOICES[id].label}`,
      hint: grid === id ? 'current' : undefined,
      keywords: 'layout multiple charts split',
      run: () => {
        setGrid(id);
      },
    });
  }
  for (const key of SYNC_KEYS) {
    commands.push({
      id: `sync-${key}`,
      group: 'Chart',
      label: `${sync[key] ? 'Stop syncing' : 'Sync'} ${SYNC_LABELS[key]} between the charts`,
      keywords: 'grid multiple charts link',
      run: () => {
        setSync(key, !sync[key]);
      },
    });
  }
  for (const range of RANGES) {
    commands.push({
      id: `range-${range}`,
      group: 'Chart',
      label: `Show ${RANGE_LABEL[range].toLowerCase()}`,
      hint: range,
      keywords: 'range zoom',
      run: () => {
        withChart(() => {
          act().selectRange(range); // after the view the layout was left on
        });
      },
    });
  }
  const toggles: [string, boolean, string, string, () => void][] = [
    [
      'log',
      chart.scaleMode === 'log',
      'logarithmic scale',
      'log',
      () => {
        act().toggleScaleMode('log');
      },
    ],
    [
      'percent',
      chart.scaleMode === 'percent',
      'percent scale',
      '%',
      () => {
        act().toggleScaleMode('percent');
      },
    ],
    [
      'indexed',
      chart.scaleMode === 'indexed',
      'indexed to 100 scale',
      '100',
      () => {
        act().toggleScaleMode('indexed');
      },
    ],
    [
      'auto',
      chart.autoScale,
      'auto-fit price scale',
      'auto',
      () => {
        act().setAutoScale(!chart.autoScale);
      },
    ],
    [
      'adjusted',
      chart.adjusted,
      'dividend adjustment',
      'ADJ',
      () => {
        act().setAdjusted(!chart.adjusted);
      },
    ],
  ];
  for (const [id, on, what, hint, run] of toggles) {
    // A locked scale (LP7) is off in the palette as in the bottom bar.
    if (scaleLock !== null && (id === 'log' || id === 'percent' || id === 'indexed')) continue;
    commands.push({
      id,
      group: 'Chart',
      label: `${on ? 'Turn off' : 'Turn on'} ${what}`,
      hint,
      run,
    });
  }
  commands.push(
    {
      id: 'theme',
      group: 'View',
      label: `Switch to ${isLightTheme(theme) ? 'dark' : 'light'} theme`,
      keywords: 'dark light mode colors',
      run: toggleTheme,
    },
    {
      id: 'amounts',
      group: 'View',
      label: amountsHidden ? 'Show my amounts' : 'Hide my amounts',
      hint: 'Alt+Shift+M',
      keywords: 'privacy private money mask balance',
      run: toggleAmounts,
    },
    {
      id: 'demo',
      group: 'View',
      label: 'Demo steps',
      keywords: 'check pending handoff report passed failed demo day claude',
      run: toggleDemo,
    },
    {
      id: 'explain',
      group: 'View',
      label: `Explain mode: ${explaining ? 'turn off' : 'show where the numbers come from'}`,
      hint: 'Alt+W',
      keywords: 'why source formula how computed breakdown',
      run: toggleExplainMode,
    },
    ...(
      [
        ['watchlist', 'watchlist', 'sidebar symbols'],
        ['alerts', 'alerts', 'open tab alert log notifications price crossing'],
        ['scan', 'scan', 'open tab orb opening range breakout setups screen matched rule'],
        ['desk', 'desk', 'open tab day trade desk steps scan to journal walk a trade'],
        ['objects', 'object tree', 'drawings indicators list hide lock'],
        ['data', 'data window', 'values crosshair ohlc'],
        ['gaps', 'gaps panel', 'structure gap list'],
        ['stats', 'statistics', 'open tab returns histogram range'],
        ['forecast', 'forecast', 'open tab prediction next bars fan validation'],
        ['volatility', 'volatility', 'open tab cone hv har squeeze'],
        ['tradeplan', 'trade plan', 'open tab stop target position size'],
        ['equity', 'equity compare', 'open tab espp rsu employee stock regular buyer 102'],
        ['risk', 'risk', 'open tab var es value at risk'],
        ['regime', 'regime', 'open tab trend mean reversion hurst variance ratio'],
        ['plane', 'phase plane', 'open tab rule region scatter two indicators trail'],
        ['schematic', 'schematic', 'open tab rule gates wires circuit and or not latch'],
        ['news', 'news', 'open tab headlines event study unusual'],
        ['strategy', 'strategy', 'open tab backtest signals rules profile day swing position'],
      ] as const
    ).map(([tab, name, keywords]) => ({
      id: `sidebar-${tab}`,
      group: 'View',
      label: `${showsTab({ watchlist, sidebarTab, sidebarBelow }, tab) ? 'Hide' : 'Show'} ${name}`,
      keywords,
      run: () => {
        ui().showSidebar(tab, narrow);
      },
    })),
    {
      id: 'chart-csv',
      group: 'Chart',
      label: 'Download CSV: bars',
      keywords: 'export csv excel bars ohlc indicators values spreadsheet',
      run: () => {
        withChart(() => {
          const why = downloadChartBars(useChartDataStore.getState().data, zonesOf(symbols));
          if (why !== null) ui().showToast(why);
        });
      },
    },
    {
      id: 'chart-find',
      group: 'Chart',
      label: 'Find a condition on the chart…',
      hint: 'Ctrl+F',
      keywords: 'find search next previous occurrence expression rule true event',
      run: () => {
        ui().setView('chart');
        useFindStore.getState().show(false);
      },
    },
    {
      id: 'chart-cursors',
      group: 'Chart',
      label: 'Place the cursors A and B',
      keywords: 'cursor measure compare two bars difference delta markers data window',
      run: () => {
        ui().setView('chart');
        withChart(placeCursors);
      },
    },
    {
      id: 'chart-period',
      group: 'Chart',
      label: 'Draw an earlier period over the chart…',
      keywords: 'compare period over period last year seasonality overlay history same symbol',
      run: () => {
        ui().setView('chart');
        ui().openModal('period');
      },
    },
    {
      id: 'alert-create',
      group: 'Chart',
      label: 'Create alert…',
      hint: 'Alt+A',
      keywords: 'alert notify price crossing level indicator condition bell',
      run: () => {
        ui().openModal('alert');
      },
    },
    {
      id: 'learn-index',
      group: 'Learn',
      label: 'Open a learn page…',
      keywords: 'learn education math explanation index',
      run: () => {
        ui().openModal('learnIndex');
      },
    },
    ...(learnPages ?? []).map((page) => ({
      id: `learn-${page.slug}`,
      group: 'Learn',
      label: `Learn: ${page.title}`,
      keywords: `learn ${page.slug} math`,
      run: () => {
        ui().openLearn(`${PAGE_PREFIX}${page.slug}`);
      },
    })),
    {
      id: 'go-chart',
      group: 'View',
      label: 'Go to chart',
      keywords: 'candles symbol indicators drawings page',
      run: () => {
        ui().setView('chart');
      },
    },
    {
      id: 'go-calendar',
      group: 'View',
      label: 'Open calendar',
      keywords: 'earnings dividends splits holidays half days early close bank of israel rate',
      run: () => {
        ui().setView('calendar');
      },
    },
    {
      id: 'go-screener',
      group: 'View',
      label: 'Open screener',
      keywords: 'screen filter scan stocks fields saved screens universe watchlist',
      run: () => {
        ui().setView('screener');
      },
    },
    {
      id: 'go-board',
      group: 'View',
      label: 'Open watch board',
      keywords: 'watchers live board distance closest firing state telegram',
      run: () => {
        ui().setView('board');
      },
    },
    {
      id: 'go-today',
      group: 'View',
      label: 'Open Today',
      keywords: 'today home since last look what changed fired fills calendar movers news',
      run: () => {
        ui().setView('today');
      },
    },
    {
      id: 'go-wall',
      group: 'View',
      label: 'Open wall',
      keywords: 'wall of charts small multiples grid list watchlist holdings screener movers scan',
      run: () => {
        ui().setView('wall');
      },
    },
    {
      id: 'go-status',
      group: 'View',
      label: 'Open status',
      keywords: 'background services health errors telegram backups news alerts late working',
      run: () => {
        ui().setView('status');
      },
    },
    {
      id: 'go-portfolio',
      group: 'View',
      label: 'Open portfolio',
      keywords: 'real portfolio ledger holdings transactions cost basis fifo import csv broker',
      run: () => {
        ui().setView('portfolio');
      },
    },
    {
      id: 'go-markets',
      group: 'View',
      label: 'Go to markets',
      keywords: 'overview indexes sectors map movers breadth news macro page',
      run: () => {
        ui().setView('markets');
      },
    },
    {
      id: 'go-research',
      group: 'View',
      label: 'Go to sectors',
      keywords: 'sectors rotation correlation breadth relative strength page',
      run: () => {
        ui().setView('research');
      },
    },
    {
      id: 'go-planner',
      group: 'View',
      label: 'Go to planner',
      keywords: 'home apartment mortgage market compare withdraw page',
      run: () => {
        ui().setView('planner');
      },
    },
    {
      id: 'go-agents',
      group: 'View',
      label: 'Go to agents',
      keywords: 'recommendations tickets orders paper agent model board page',
      run: () => {
        ui().setView('agents');
      },
    },
    {
      id: 'shortcuts',
      group: 'View',
      label: 'Show keyboard shortcuts',
      hint: '?',
      run: () => {
        ui().openModal('shortcuts');
      },
    },
    // A page beside the chart, on a second screen (FL1, ADR 0245): this window stays where it is.
    ...VIEW_ORDER.filter((view) => !['chart', 'day', 'symbol', 'alerts'].includes(view)).map(
      (view) => ({
        id: `window-${view}`,
        group: 'New window',
        label: `Open ${view === 'today' ? 'Today' : VIEW_NAME[view].toLowerCase()} in a new window`,
        keywords: 'second screen monitor',
        run: () => {
          const tab = ui().pageTabs[view] ?? null;
          const page = windowAddress('page', formatRoute({ view, tab, profile: null }));
          window.open(page, '_blank', 'popup,noopener');
        },
      }),
    ),
  );
  // The chart on another screen, on the symbol of this one (DH7).
  if (windowRole !== 'follow')
    commands.push({
      id: 'window-follow',
      group: 'New window',
      label: 'Open a chart that follows this one in a new window',
      keywords: 'second screen monitor linked symbol',
      run: () => {
        void openFollower();
      },
    });
  for (const info of symbols) {
    commands.push({
      id: `symbol-${info.symbol}`,
      group: 'Symbols',
      label: `${info.display} · ${info.name}`,
      hint: info.exchange,
      keywords: info.symbol,
      run: () => {
        showOnChart(info.symbol);
      },
    });
    commands.push({
      id: `page-${info.symbol}`,
      group: 'Symbol pages',
      label: `${info.display} · its page`,
      hint: info.symbol === replayed ? 'after the replay' : undefined,
      keywords: `${info.symbol} ${info.name}`,
      run: () => {
        if (info.symbol === replayed)
          ui().showToast(`${info.display}: its page opens after the replay`);
        else ui().openPage('symbol', info.symbol);
      },
    });
  }
  for (const spec of specs) {
    commands.push({
      id: `add-${spec.id}`,
      group: 'Add indicator',
      label: `Add ${spec.name}`,
      hint: spec.shortName,
      keywords: spec.description,
      run: () => {
        addIndicator(spec);
      },
    });
  }
  // Templates (LP6): each one Replace or Add on the active chart.
  for (const template of templates) {
    for (const mode of ['replace', 'add'] as const) {
      commands.push({
        id: `template-${mode}-${template.name}`,
        group: 'Templates',
        label: `Apply template: ${template.name} (${mode === 'replace' ? 'Replace' : 'Add'})`,
        hint: template.problems.length > 0 ? "can't apply" : undefined,
        keywords: template.items.map((i) => i.id).join(' '),
        run: () => {
          withChart(() => {
            applyTemplate(template, mode, specs); // with its panes' heights
          });
        },
      });
    }
  }
  if (instances.length > 0)
    commands.push({
      id: 'template-save',
      group: 'Templates',
      label: 'Save indicators as template…',
      keywords: 'template preset',
      run: () => {
        ui().openModal('templateSave');
      },
    });
  // Ctrl+K works on every view (UX5): a command on the chart goes to the chart first.
  const onChart = (c: Command) =>
    ['On the chart', 'Chart', 'Add indicator', 'Templates'].includes(c.group) ||
    c.id.startsWith('sidebar-');
  // Before anything is typed (UX5): the views, the learn index and the chart's actions.
  const actions = commands.map((c) => ({
    ...c,
    run: onChart(c)
      ? () => {
          ui().setView('chart');
          c.run();
        }
      : c.run,
    featured:
      c.group === 'View' ||
      c.id === 'learn-index' ||
      (c.group === 'Chart' && !c.id.startsWith('interval-')),
  }));
  return [...actions, ...finds];
}
