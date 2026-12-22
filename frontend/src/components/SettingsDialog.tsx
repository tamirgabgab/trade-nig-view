import { useQueryClient } from '@tanstack/react-query';
import { useLayoutEffect, useRef, useState } from 'react';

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
import { sanitizePlanner } from '../store/plannerSettings.ts';
import { sanitizePortfolio } from '../store/portfolioSettings.ts';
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
import { downloadBlob } from './downloadBlob.ts';
import { GeneralSettings } from './GeneralSettings.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { ModalShell } from './ModalShell.tsx';
import { MyDefaultsSettings } from './MyDefaultsSettings.tsx';
import { IndicatorsDrawingsSettings } from './IndicatorsDrawingsSettings.tsx';
import { MarketDataSettings } from './MarketDataSettings.tsx';
import { NotificationsSettings } from './NotificationsSettings.tsx';
import { NumbersSettings } from './NumbersSettings.tsx';
import { PlannerSettings } from './PlannerSettings.tsx';
import { EquitySettings } from './EquitySettings.tsx';
import styles from './SettingsDialog.module.css';
import { tabPanel } from './tabPanel.ts';
import { PrivacySettings } from './PrivacySettings.tsx';
import { PortfolioSettings } from './PortfolioSettings.tsx';
import { QuantSettings } from './QuantSettings.tsx';
import { StorageSettings } from './StorageSettings.tsx';
import { TaxSettings } from './TaxSettings.tsx';
import { Tabs } from './Tabs.tsx';
import { usePresence } from './usePresence.ts';

const SECTIONS = [
  ['general', 'General'],
  ['appearance', 'Appearance'],
  ['chart', 'Chart'],
  ['numbers', 'Numbers'],
  ['dates', 'Dates & time'],
  ['currency', 'Currency'],
  ['day-trading', 'Day trading'],
  ['market-data', 'Market data'],
  ['calculations', 'Calculations'],
  ['backtests', 'Backtests'],
  ['quant', 'Quant'],
  ['planner', 'Planner'],
  ['equity', 'Equity'],
  ['portfolio', 'Portfolio'],
  ['tax', 'Tax'],
  ['agents', 'Agents'],
  ['claude', 'Claude'],
  ['notifications', 'Notifications'],
  ['tools', 'Indicators & drawings'],
  ['my-defaults', 'My defaults'],
  ['storage', 'Storage'],
  ['privacy', 'Keys & privacy'],
  ['about', 'About'],
] as const;
type Section = (typeof SECTIONS)[number][0];

/** The guide's heading anchor where it differs from the section id. */
const GUIDE_ANCHORS: Partial<Record<Section, string>> = {
  dates: 'dates-time',
  tools: 'indicators-drawings',
  privacy: 'keys-privacy',
};

/** What Search finds: each setting's name and its section (its id is the guide's anchor) (shortcut: a fixed list, kept by hand
 *  with the sections; a later round may build it from the controls). */
const INDEX: readonly (readonly [string, Section])[] = [
  ['Side panel tabs', 'general'],
  ['Names beside the rail’s icons', 'general'],
  ['Start-up view', 'general'],
  ['Sectors opens on', 'general'],
  ['Planner opens on', 'general'],
  ['Agents opens on', 'general'],
  ['Agents opens on the newest model’s profile', 'general'],
  ['Restore the last session', 'general'],
  ['Start-up symbol', 'general'],
  ['Start-up interval', 'general'],
  ['Ask before', 'general'],
  ['Messages stay', 'general'],
  ['Sounds', 'general'],
  ['Volume', 'general'],
  ['Test sound', 'general'],
  ['Browser notifications', 'general'],
  ['Theme', 'appearance'],
  ['Accent', 'appearance'],
  ['Text size', 'appearance'],
  ['Chart text', 'appearance'],
  ['Font', 'appearance'],
  ['Numbers font', 'appearance'],
  ['Density', 'appearance'],
  ['Motion', 'appearance'],
  ['Focus ring', 'appearance'],
  ['Gain and loss colors', 'appearance'],
  ['Gain and loss text', 'appearance'],
  ['Correlation colors', 'appearance'],
  ['Chart background', 'appearance'],
  ['Background image', 'appearance'],
  ['Symbol watermark', 'appearance'],
  ['Market pulse', 'appearance'],
  ['Watchlist heatmap', 'appearance'],
  ['Candle colors', 'chart'],
  ['Last price line', 'chart'],
  ['Volume', 'chart'],
  ['Quiet volume', 'chart'],
  ['Grid lines', 'chart'],
  ['Crosshair', 'chart'],
  ['Legend values', 'chart'],
  ['Bars at opening', 'chart'],
  ['Right margin', 'chart'],
  ['Session breaks', 'chart'],
  ['Countdown', 'chart'],
  ['Logic analyzer lanes', 'chart'],
  ['Markers on the bars: earnings, dividends, splits, half days', 'chart'],
  ['Markers of my journal and the paper accounts', 'chart'],
  ['Grid of charts split', 'chart'],
  ['Small chart', 'chart'],
  ['Volume profile rows, value area and width', 'chart'],
  ['New chart extended hours (ETH)', 'chart'],
  ['New chart adjusted (ADJ)', 'chart'],
  ['Default chart', 'chart'],
  ['Save as default chart', 'chart'],
  ['Reset default chart', 'chart'],
  ['Digits after the point', 'numbers'],
  ['Prices', 'numbers'],
  ['Rounding', 'numbers'],
  ['Thousands separator', 'numbers'],
  ['Negative numbers', 'numbers'],
  ['Large numbers', 'numbers'],
  ['Zero', 'numbers'],
  ['Plus sign on gains', 'numbers'],
  ['Color gains and losses', 'numbers'],
  ['Number preview', 'numbers'],
  ['Date format', 'dates'],
  ['Clock', 'dates'],
  ['Week starts on', 'dates'],
  ['Seconds', 'dates'],
  ['Relative times', 'dates'],
  ['Time zone', 'dates'],
  ['Calendar export: a timed event lasts', 'dates'],
  ['Shekel sign', 'currency'],
  ['Dollar sign', 'currency'],
  ['Sign’s place', 'currency'],
  ['Euro sign', 'currency'],
  ['Pound sign', 'currency'],
  ['Home currency', 'currency'],
  ['Totals in both currencies', 'currency'],
  ['Interval confidence', 'day-trading'],
  ['Recent window', 'day-trading'],
  ['Near the break-even', 'day-trading'],
  ['Firings a cell needs', 'day-trading'],
  ['Neither warning', 'day-trading'],
  ['Sizing account', 'day-trading'],
  ['Max loss a trade', 'day-trading'],
  ['Position cap', 'day-trading'],
  ['Largest order', 'day-trading'],
  ['Cash buffer', 'day-trading'],
  ['Least reward to risk', 'day-trading'],
  ['Kelly share', 'day-trading'],
  ['Evidence ladder', 'day-trading'],
  ['Correlation', 'day-trading'],
  ['Smallest slice of a list', 'day-trading'],
  ['Day’s risk at the stops', 'day-trading'],
  ['Trades a day', 'day-trading'],
  ['Entry window', 'day-trading'],
  ['MOVING at % from yesterday’s close', 'day-trading'],
  ['New and earnings headlines, days back', 'day-trading'],
  ['Tags shown', 'day-trading'],
  ['Require a History Run before a decision', 'day-trading'],
  ['Desk steps shown', 'day-trading'],
  ['Magnet', 'tools'],
  ['Stay in drawing mode', 'tools'],
  ['Recent symbols in search', 'tools'],
  ['Favourite indicators', 'tools'],
  ['My indicators', 'tools'],
  ['My drawing tools', 'tools'],
  ['Risk tab defaults', 'my-defaults'],
  ['Setup history defaults', 'my-defaults'],
  ['Trade plan defaults', 'my-defaults'],
  ['Annualisation', 'calculations'],
  ['Risk-free rate', 'calculations'],
  ['Standard deviation', 'calculations'],
  ['VaR levels', 'calculations'],
  ['Luck check draws', 'calculations'],
  ['Seed', 'calculations'],
  ['Held out', 'calculations'],
  ['Trades a leaderboard row needs', 'calculations'],
  ['Capital', 'backtests'],
  ['Commission % a fill', 'backtests'],
  ['A coin’s commission % a fill', 'backtests'],
  ['Slippage, bps', 'backtests'],
  ['Commission a unit', 'backtests'],
  ['Commission a fill', 'backtests'],
  ['Measured spread', 'backtests'],
  ['Auction fills', 'backtests'],
  ['Sizing', 'backtests'],
  ['Sizing value', 'backtests'],
  ['Profile at start-up', 'backtests'],
  ['Account capital', 'agents'],
  ['Portfolio target volatility', 'agents'],
  ['Limits of', 'agents'],
  ['Recommendations a board', 'agents'],
  ['Price check every', 'day-trading'],
  ['Indicator check every', 'day-trading'],
  ['An Every alert again after', 'day-trading'],
  ['Screen refresh every', 'day-trading'],
  ['Firings kept in the history', 'day-trading'],
  ['Delete dated alerts after', 'day-trading'],
  ['Earnings headlines shown', 'day-trading'],
  ['Bars with headlines listed', 'day-trading'],
  ['Show news marks on the chart', 'day-trading'],
  ['Same time of day', 'day-trading'],
  ['Flat by', 'day-trading'],
  ['Target with a stop rule', 'day-trading'],
  ["Stop beyond the winners' MAE, percentile", 'day-trading'],
  ["Target at the firings' MFE, percentile", 'day-trading'],
  ['Stop at least × the spread', 'day-trading'],
  ['Opening range (minutes)', 'day-trading'],
  ['Volume multiple', 'day-trading'],
  ['Rank by', 'day-trading'],
  ['Relative volume over (days)', 'day-trading'],
  ['Liquidity minimum', 'day-trading'],
  ['Scan the universe', 'day-trading'],
  ['Re-arm distance', 'day-trading'],
  ['% move', 'day-trading'],
  ['Flat-by alert', 'day-trading'],
  ['Opening bell', 'day-trading'],
  ['Range coverage', 'day-trading'],
  ['Calibration', 'day-trading'],
  ['Least events', 'day-trading'],
  ['Least residuals', 'day-trading'],
  ['Close searched', 'day-trading'],
  ['Wicks up to', 'day-trading'],
  ["Range's tolerance", 'day-trading'],
  ['Grid points each side', 'day-trading'],
  ['Reliability bins', 'day-trading'],
  ['Decisions a bin needs', 'day-trading'],
  ['Decisions a Brier score needs', 'day-trading'],
  ['Decisions a tag needs', 'day-trading'],
  ['No “entered” on a BLOCK', 'day-trading'],
  ['Worlds', 'planner'],
  ['Retire worlds', 'planner'],
  ['Seed', 'planner'],
  ['Block, months', 'planner'],
  ['Background from worlds', 'planner'],
  ['Inflation source', 'planner'],
  ['Inflation mean', 'planner'],
  ['Inflation σ', 'planner'],
  ['Inflation persistence', 'planner'],
  ['Early study-fund tax', 'planner'],
  ['Study fund', 'planner'],
  ['Provident fund', 'planner'],
  ['Retirement age', 'planner'],
  ['Salary growth', 'equity'],
  ['Credit points', 'equity'],
  ['Start, years back', 'equity'],
  ['Compared index', 'equity'],
  ['Start month', 'equity'],
  ['National Insurance and health on the work income', 'equity'],
  ['Contribution', 'equity'],
  ['Offering, months', 'equity'],
  ['The $25,000 a year limit', 'equity'],
  ['Leftover', 'equity'],
  ['Track', 'equity'],
  ['ESPP sale', 'equity'],
  ['Grant', 'equity'],
  ['Grants', 'equity'],
  ['Vest, years', 'equity'],
  ['Cliff, months', 'equity'],
  ['Vests', 'equity'],
  ['RSU sale', 'equity'],
  ['Worlds from', 'equity'],
  ['Drawn months', 'equity'],
  ['Equity worlds', 'equity'],
  ['Equity seed', 'equity'],
  ['Equity block, months', 'equity'],
  ['Years from the start', 'equity'],
  ['Stock mean', 'equity'],
  ['Stock volatility', 'equity'],
  ['Assumed CPI', 'equity'],
  ['A new Market plan adds the Equity sales', 'equity'],
  ['Lookback, months', 'equity'],
  ['Capital rate', 'equity'],
  ['Marginal rate', 'equity'],
  ['Sweep months back', 'equity'],
  ['Sweep step', 'equity'],
  ['Sweep holding, months', 'equity'],
  ['Sweep metric', 'equity'],
  ['Show the concentration line', 'equity'],
  ['Worlds values first', 'equity'],
  ['Equity opens on', 'equity'],
  ['Board capital', 'agents'],
  ['Board target volatility', 'agents'],
  ['Show the meta-label filter', 'agents'],
  ['Checks every (seconds)', 'agents'],
  ['Background from', 'agents'],
  ['Background hours', 'agents'],
  ['Background always, from the Windows sign-in', 'agents'],
  ['Send alerts to Telegram', 'notifications'],
  ['Send a test message', 'notifications'],
  ['Quiet hours', 'notifications'],
  ['Quiet from', 'notifications'],
  ['Quiet to', 'notifications'],
  ['Drop what rings in quiet hours', 'notifications'],
  ['Messages a day', 'notifications'],
  ['Stale after (hours)', 'notifications'],
  ['Say when ChartLab is back after a gap', 'notifications'],
  ['Gap of (minutes)', 'notifications'],
  ['A daily “alive” message', 'notifications'],
  ['Alive message at', 'notifications'],
  ['Channels', 'notifications'],
  ['Events a model needs', 'agents'],
  ['Events a variable for GAM', 'agents'],
  ['Up to GAM above', 'agents'],
  ['Down to linear below', 'agents'],
  ['Claude model and effort', 'claude'],
  ['Longest answer', 'claude'],
  ['Monthly budget', 'claude'],
  ['Tool calls an answer', 'claude'],
  ['Proposals an answer', 'claude'],
  ['Research runs a day', 'claude'],
  ['Conversations kept', 'claude'],
  ['Providers, in order', 'market-data'],
  ['Offline', 'market-data'],
  ['Watchlist prices every', 'market-data'],
  ['Minute bars cached', 'market-data'],
  ['Other bars cached', 'market-data'],
  ['Bank of Israel series kept', 'market-data'],
  ['Headlines every', 'market-data'],
  ['Background checks every', 'market-data'],
  ['Backfill from', 'market-data'],
  ['Dollar rate source', 'market-data'],
  ['Backups', 'storage'],
  ['Back up now', 'storage'],
  ['On disk', 'storage'],
  ['Clear the bars cache', 'storage'],
  ['Back app.db up', 'storage'],
  ['Keep daily', 'storage'],
  ['Keep weekly', 'storage'],
  ['Keep monthly', 'storage'],
  ['Back bars.db up', 'storage'],
  ['Keep bars.db backups', 'storage'],
  ['Second backup folder', 'storage'],
  ['Memory a request may use', 'storage'],
  ['Bars a strategy run reads', 'storage'],
  ['This browser', 'storage'],
  ['Forget local layout state', 'storage'],
  ['Regression window', 'quant'],
  ['Shortest half-life', 'quant'],
  ['Longest half-life', 'quant'],
  ['Candidate beyond |s|', 'quant'],
  ['Covariance', 'quant'],
  ['Expected return', 'quant'],
  ['Covariance window', 'quant'],
  ['EWMA decay λ', 'quant'],
  ['Risk aversion λ', 'quant'],
  ['Seasonality: days a cell, turn of the month, Holm level', 'quant'],
  ['Break range needs at least', 'quant'],
  ['Factor regression days and significant |t|', 'quant'],
  ['Research agent conditions and pairs', 'quant'],
  ['Calibration bins', 'quant'],
  ['Smallest trade', 'portfolio'],
  ['Largest fee', 'portfolio'],
  ['VaR level', 'portfolio'],
  ['One holding above', 'portfolio'],
  ['One currency above', 'portfolio'],
  ['One sector above', 'portfolio'],
  ["One holding's share of the VaR above", 'portfolio'],
  ['The five largest together above', 'portfolio'],
  ['A group farther from its target than', 'portfolio'],
  ['Messages when a portfolio rule is crossed', 'portfolio'],
  ['Again only once below by', 'portfolio'],
  ['A typed balance or price is old after', 'portfolio'],
  ['Telegram too (portfolio rules)', 'portfolio'],
  ['Gains tax', 'tax'],
  ['Dividend tax', 'tax'],
  ['Capital gain', 'tax'],
  ['Yearly income besides the portfolio (surtax)', 'tax'],
  ['Loss rules: strict, by the law, lenient', 'tax'],
  ['Set losses against gains', 'tax'],
  ['Losses from abroad go first against income from abroad', 'tax'],
  ['Set losses against dividends too', 'tax'],
  ['Also against what Israeli funds paid out', 'tax'],
  ['Carry the rest to later years', 'tax'],
  ['Losses the half-year advance counts', 'tax'],
  ['Remind of the half-year report', 'tax'],
  ['Keys', 'privacy'],
  ['What leaves the machine', 'privacy'],
  ['Log level', 'privacy'],
  ['Let Claude read my real portfolio', 'privacy'],
  ['Versions', 'about'],
  ['Data folder', 'about'],
  ['Copy diagnostics', 'about'],
  ['Chart library attribution', 'about'],
];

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

/** The settings file, and (LP6) the templates and (LP9) the saved screens beside them when there
 *  are any to read. */
function download(
  settings: AppSettings,
  templates: readonly NamedTemplate[] | null,
  screens: readonly NamedScreen[] | null,
) {
  const file = {
    app: 'ChartLab settings',
    schema_version: 4,
    settings,
    ...(templates === null ? {} : { templates: namedDoc(templates) }),
    ...(screens === null || screens.length === 0 ? {} : { screens }),
  };
  downloadBlob(
    new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' }),
    'chartlab-settings.json',
  );
}

/**
 * Settings (the gear, DEF0, ADR 0119): the sections in a list, a search over every setting,
 * Reset section and Reset all (with Undo), and the settings exported to or imported from a JSON
 * file. Every change applies at once and is saved to `app.db` (`settingsSync`).
 */
export function SettingsDialog() {
  const open = useUiStore((s) => s.modal === 'settings');
  const closeModal = useUiStore((s) => s.closeModal);
  const showToast = useUiStore((s) => s.showToast);
  const [section, setSection] = useState<Section>('general');
  // A notification's link (UT4) opens on its section, once per opening.
  const at = useUiStore((s) => (s.modal === 'settings' ? s.settingsSection : null));
  const [taken, setTaken] = useState<string | null>(null);
  if (at !== taken) {
    setTaken(at);
    const found = SECTIONS.find(([id]) => id === at)?.[0];
    if (found) setSection(found);
  }
  const [query, setQuery] = useState('');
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
  if (shown === null) return null;

  const resettable = RESETTABLE.find((s) => s === section.replace('-', '_'));
  // A typed ' finds a ’ and the other way round.
  const plain = (text: string) => text.toLowerCase().replaceAll('’', "'");
  const found = INDEX.filter(([name]) => plain(name).includes(plain(query.trim())));
  const names = Object.fromEntries(SECTIONS);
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
        // Settings › Tax shows the Planner's and the Portfolio's tax choices: they go back with it,
        // and stay when only the Planner or the Portfolio does.
        const from = parts.includes('tax') ? defaults : before;
        const { gains_tax_pct, dividend_tax_pct, losses } = sanitizePlanner(from.planner);
        next.planner = { ...next.planner, gains_tax_pct, dividend_tax_pct, losses };
        const {
          tax_base,
          yearly_income_ils,
          bought_back,
          bought_back_days,
          min_saving_ils,
          advance_losses,
          advance_remind_days,
        } = sanitizePortfolio(from.portfolio);
        next.portfolio = {
          ...next.portfolio,
          tax_base,
          yearly_income_ils,
          bought_back,
          bought_back_days,
          min_saving_ils,
          advance_losses,
          advance_remind_days,
        };
        next.tools = {
          ...next.tools,
          favourites: before.tools.favourites ?? [],
          recent: before.tools.recent ?? [],
          lanes: before.tools.lanes ?? {}, // the user's own work, as the favourites
        };
        setDocument(next);
        showToast(message, () => {
          setDocument(before);
        });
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
            tabs={SECTIONS}
            value={section}
            onChange={(next) => {
              setSection(next);
              setQuery('');
            }}
            vertical
            className={styles.sections}
            tabClassName={styles.section}
          />
        </div>
        {/* The results take the open section's place, so the tab keeps its panel. */}
        <div className={styles.body} {...tabPanel('settings', section)}>
          {query.trim() !== '' ? (
            found.length === 0 ? (
              <p className={styles.hint}>No setting matches “{query.trim()}”.</p>
            ) : (
              <ul className={styles.results} aria-label="Search results">
                {found.map(([name, at]) => (
                  <li key={`${name} ${at}`}>
                    <Button
                      variant="ghost"
                      onClick={() => {
                        setSection(at);
                        setQuery('');
                      }}
                    >
                      {name} · {names[at]}
                    </Button>
                  </li>
                ))}
              </ul>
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
          ) : section === 'storage' ? (
            <>
              <DataSettings />
              <StorageSettings />
            </>
          ) : (
            <AboutSettings />
          )}
          {query.trim() === '' && resettable !== undefined && (
            <Button
              className={styles.resetSection}
              onClick={() => {
                reset([resettable], `${names[section] ?? ''} is back to the app’s defaults.`);
              }}
            >
              Reset section
            </Button>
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
