import { useQuery, useQueryClient } from '@tanstack/react-query';

import { useAlerts } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { useExpressions } from '../api/expressions.ts';
import { fetchLayouts } from '../api/layouts.ts';
import { fetchSavedRun, useSavedRuns } from '../api/savedRuns.ts';
import { useScreens } from '../api/screens.ts';
import { useSymbolNotes } from '../api/symbolNotes.ts';
import { useShownWatchlists } from '../api/watchlists.ts';
import { PORTFOLIO_SECTIONS } from '../portfolio/sections.ts';
import { PAGE_TABS, VIEW_NAME } from '../routes.ts';
import { useFindStore } from '../store/findStore.ts';
import { openLayout } from '../store/layoutSync.ts';
import { openScreen } from '../store/screenerDraftStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { formatDay } from './calendar.ts';
import type { Command, LATER_GROUPS } from './commands.ts';
import { plural } from './formatNumber.ts';
import { runTitle } from './runDiff.ts';
import { INDEX, SECTIONS } from './settingsIndex.ts';
import { symbolName } from './symbolName.ts';

type Tabbed = keyof typeof PAGE_TABS;
/** What a tab holds, where its name does not say it (the Portfolio's sections are listed). */
const TAB_WORDS: Record<string, string> = {
  'research/returns': 'performance sector etf',
  'research/strength': 'rrg momentum benchmark',
  'research/correlation': 'matrix diversification',
  'research/residuals': 'statistical arbitrage pairs mean reversion',
  'research/portfolio': 'weights optimise risk parity black litterman',
  'research/etfs': 'sma rotation style analysis',
  'research/relations': 'pairs clusters correlation breaks lead lag',
  'research/universe': 'ranking factors s&p 500 cross section',
  'research/events': 'event study condition what happened after',
  'planner/market': 'monte carlo saving simulation deposit',
  'planner/home': 'mortgage buy rent home house',
  'planner/compare': 'apartment or market',
  'planner/withdraw': 'retirement income safe rate',
  'planner/equity': 'espp rsu employee stock section 102',
  'planner/track': 'saved plan against what happened',
  'agents/recommendations': 'tickets orders board',
  'agents/ranking': 'model features composite',
  'agents/accounts': 'paper equity positions trend portfolio',
  'agents/home': 'waiting stages bots life cycle failure log retired ideas',
  'agents/research': 'proposals claude overnight conditions',
  'agents/paper': 'ppo reinforcement learning',
  'agents/reviews': 'weekly claude review',
  'portfolio/holdings': 'positions gains ledger health splits prices',
  'portfolio/performance': 'value chart benchmark',
  'portfolio/allocation': 'targets weights sector currency',
  'portfolio/risk': 'rules concentration',
  'portfolio/worth': 'apartment loans everything together',
  'portfolio/goals': 'target amount date monthly saving',
};

/** Where Ctrl+K can go beside the actions (WV3, ADR 0263): the pages' tabs and the Portfolio's
 *  sections, every setting, then what the user saved. */
export function usePaletteFinds(): Command[] {
  const client = useQueryClient();
  const notes = useSymbolNotes().data;
  const alerts = useAlerts().data?.alerts ?? [];
  const screens = useScreens().data ?? [];
  const runs = useSavedRuns().data ?? [];
  const layouts =
    useQuery({ queryKey: ['layouts'], queryFn: ({ signal }) => fetchLayouts(signal) }).data ?? [];
  const lists = useShownWatchlists() ?? [];
  const expressions = useExpressions().data?.expressions ?? [];
  const ui = useUiStore.getState;

  const finds: Command[] = [];
  const add = (
    group: (typeof LATER_GROUPS)[number],
    id: string,
    label: string,
    keywords: string,
    run: () => void,
    hint?: string,
  ) => {
    finds.push({ id: `${group}-${id}`, group, label, keywords, run, hint });
  };

  for (const view of Object.keys(PAGE_TABS) as Tabbed[]) {
    for (const [tab, name] of PAGE_TABS[view]) {
      const at = `${view}/${tab}`;
      add('Tabs', at, `${VIEW_NAME[view]} › ${name}`, `tab ${TAB_WORDS[at] ?? ''}`, () => {
        ui().openPage(view, tab);
      });
      for (const [of, section, words] of view === 'portfolio' ? PORTFOLIO_SECTIONS : []) {
        if (of !== tab) continue;
        add('Tabs', `${at}/${section}`, `Portfolio › ${name} › ${section}`, words, () => {
          ui().openRow({ place: 'portfolio', id: section, tab });
        });
      }
    }
  }
  for (const [id, name] of SECTIONS) {
    add('Settings', id, `Settings › ${name}`, 'options preferences', () => {
      ui().openSettingsSection(id);
    });
  }
  for (const [name, section] of INDEX) {
    const of = SECTIONS.find(([id]) => id === section)?.[1] ?? section;
    add(
      'Settings',
      `${section}/${name}`,
      name,
      'setting',
      () => {
        ui().openSettingsSection(section);
      },
      `Settings › ${of}`,
    );
  }
  for (const [symbol, { note }] of notes ?? []) {
    add('Notes', symbol, `${symbolName(symbol)}: ${note}`, `${symbol} note notes`, () => {
      ui().openModal('symbolNote', symbol);
    });
  }
  for (const a of alerts) {
    if (a.kind !== 'watcher') continue;
    const state = a.active ? undefined : 'Paused';
    add(
      'Watchers',
      a.id,
      a.title,
      'watcher alert rule',
      () => {
        ui().openRow({ place: 'watcher', id: a.id });
      },
      state,
    );
  }
  for (const s of screens) {
    add('Saved screens', s.name, s.name, 'saved screen screener', () => {
      openScreen(s);
      ui().setView('screener');
    });
  }
  for (const r of runs) {
    add(
      'Saved runs',
      String(r.id),
      runTitle(r),
      `saved run backtest ${r.summary.symbol} ${r.summary.strategy}`,
      () => {
        fetchSavedRun(client, r.id).then(
          (run) => {
            ui().setView('chart');
            ui().openSidebar('strategy');
            useStrategyStore.getState().showRun({ query: run.query, split: null, saved: r.id });
          },
          (e: unknown) => {
            ui().showError(`Could not open the run ${runTitle(r)}: ${errorText(e)}`);
          },
        );
      },
      formatDay(r.ran_at.slice(0, 10)),
    );
  }
  for (const l of layouts) {
    add(
      'Layouts',
      l.name,
      l.name,
      `layout ${l.symbol}`,
      () => {
        ui().setView('chart');
        void openLayout(l.name);
      },
      `${symbolName(l.symbol)} · ${l.interval}`,
    );
  }
  for (const l of lists) {
    const symbols = l.sections.flatMap((s) => s.symbols);
    add(
      'Watchlists',
      l.name,
      l.name,
      'watchlist list',
      () => {
        useWatchlistStore.getState().setActive(l.name);
        ui().setView('chart');
        ui().openSidebar('watchlist');
      },
      plural(symbols.length, 'symbol'),
    );
  }
  for (const e of expressions) {
    add('Saved expressions', e.name, `$${e.name}: ${e.text}`, 'saved expression find', () => {
      ui().setView('chart');
      useFindStore.getState().setText(`$${e.name}`);
      useFindStore.getState().show(false);
    });
  }
  return finds;
}
