import {
  BellPlus,
  ChartSpline,
  Eye,
  EyeOff,
  Keyboard,
  ListChecks,
  Maximize2,
  MessageSquare,
  Minimize2,
  Moon,
  Plus,
  Redo2,
  Rewind,
  Search,
  Settings,
  Sun,
  Undo2,
} from 'lucide-react';

import { MAX_PERIODS } from '../chart/barsByTime.ts';
import { MAX_COMPARE, useChartStore } from '../store/chartStore.ts';
import { toggleDemo } from '../store/demoStore.ts';
import { useHistoryStore } from '../store/historyStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { toggleAmounts, useSettingsStore } from '../store/settingsStore.ts';
import { isLightTheme, useThemeStore } from '../store/themeStore.ts';
import { useShownTheme } from './useShownTheme.ts';
import { useUiStore } from '../store/uiStore.ts';
import { windowRole } from '../store/windowRole.ts';
import { Brand } from './Brand.tsx';
import { ChartLayoutMenu } from './ChartLayoutMenu.tsx';
import { ChartTypeMenu } from './ChartTypeMenu.tsx';
import { FollowControl } from './FollowControl.tsx';
import { IconButton } from './IconButton.tsx';
import { InboxButton } from './InboxButton.tsx';
import { NARROW_QUERY } from './useMediaQuery.ts';
import { IntervalSwitcher } from './IntervalSwitcher.tsx';
import { MarketStrip } from './MarketStrip.tsx';
import { MinuteIntervalMenu } from './MinuteIntervalMenu.tsx';
import { MoreMenu } from './MoreMenu.tsx';
import { PageChip } from './PageChip.tsx';
import { LayoutMenu } from './LayoutMenu.tsx';
import { toggleFullscreen, useFullscreen } from './useFullscreen.ts';
import { HealthBadge } from './HealthBadge.tsx';
import { RunStatus } from './RunStatus.tsx';
import { SnapshotMenu } from './SnapshotMenu.tsx';
import { StructureMenu } from './StructureMenu.tsx';
import { symbolName } from './symbolName.ts';
import styles from './Toolbar.module.css';
import { ViewSwitch } from './ViewSwitch.tsx';

const ICON_SIZE = 18;

interface TopToolbarProps {
  className?: string | undefined;
}

/** Top bar: the brand and the view switch, then (on the chart only) symbol, interval, chart type,
 * indicators, alert, replay, undo/redo and layout; theme, shortcuts, settings, fullscreen on every
 * view. On the chart, what a narrow window leaves out of the bar is in its More menu (UX11). */
export function TopToolbar({ className }: TopToolbarProps) {
  const symbol = useChartStore((s) => s.symbol);
  const display = symbolName(symbol);
  const openModal = useUiStore((s) => s.openModal);
  const theme = useShownTheme();
  const compareFull = useChartStore(
    (s) => s.compare.length >= MAX_COMPARE && s.periods.length >= MAX_PERIODS,
  );
  const toggleTheme = useThemeStore((s) => s.toggleTheme);
  const fullscreen = useFullscreen();
  const amountsHidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const replaying = useReplayStore((s) => s.mode !== 'off');
  const chart = useUiStore((s) => s.view === 'chart');
  const strip = useSettingsStore((s) => s.general.strip.show);
  const toggleChat = useUiStore((s) => s.toggleChat);
  const canUndo = useHistoryStore((s) => s.past.length > 0);
  const canRedo = useHistoryStore((s) => s.future.length > 0);
  const undo = useHistoryStore((s) => s.undo);
  const redo = useHistoryStore((s) => s.redo);
  return (
    <header className={[styles.bar, className].join(' ')} role="toolbar" aria-label="App toolbar">
      <Brand />
      {/* The window that follows is a chart: its control takes the views' room (DH7). */}
      {(windowRole !== 'follow' || !chart) && <ViewSwitch />}
      <PageChip />
      {windowRole === 'follow' && <FollowControl />}
      {chart && (
        <>
          <span className={styles.separator} aria-hidden="true" />
          <button
            type="button"
            className={styles.symbolButton}
            aria-label={`Symbol search: ${display}`}
            aria-haspopup="dialog"
            title="Symbol search (or just start typing a ticker)"
            onClick={() => {
              openModal('symbols');
            }}
          >
            <Search size={16} aria-hidden="true" />
            {display}
          </button>
          <IconButton
            className={styles.roomBar}
            label="Compare with another symbol"
            icon={<Plus size={ICON_SIZE} />}
            aria-haspopup="dialog"
            disabled={compareFull}
            onClick={() => {
              openModal('compare');
            }}
          />
          <span className={styles.separator} aria-hidden="true" />
          <MinuteIntervalMenu />
          <IntervalSwitcher />
          <span className={styles.separator} aria-hidden="true" />
          <ChartTypeMenu />
          <IconButton
            label="Indicators"
            tooltip="Add indicator"
            className={styles.foldText}
            text="Indicators"
            shortcut="/"
            icon={<ChartSpline size={ICON_SIZE} />}
            aria-haspopup="dialog"
            onClick={() => {
              openModal('indicators');
            }}
          />
          <StructureMenu />
          <span className={styles.separator} aria-hidden="true" />
          <IconButton
            className={styles.wideOnly}
            label="Alert"
            tooltip="Create alert"
            text="Alert"
            shortcut="Alt+A"
            icon={<BellPlus size={ICON_SIZE} />}
            aria-haspopup="dialog"
            onClick={() => {
              openModal('alert');
            }}
          />
          <IconButton
            label="Replay"
            tooltip={replaying ? 'Exit bar replay' : 'Bar replay'}
            className={`${styles.foldText} ${styles.roomBar}`}
            text="Replay"
            icon={<Rewind size={ICON_SIZE} />}
            pressed={replaying}
            onClick={() => {
              if (replaying) useReplayStore.getState().exit();
              else useReplayStore.getState().start(symbol);
            }}
          />
          <span className={styles.separator} aria-hidden="true" />
          <IconButton
            className={styles.spaciousOnly}
            label="Undo"
            shortcut="Ctrl+Z"
            icon={<Undo2 size={ICON_SIZE} />}
            disabled={!canUndo}
            onClick={undo}
          />
          <IconButton
            className={styles.spaciousOnly}
            label="Redo"
            shortcut="Ctrl+Y"
            icon={<Redo2 size={ICON_SIZE} />}
            disabled={!canRedo}
            onClick={redo}
          />
        </>
      )}
      {strip && !chart ? <MarketStrip /> : <span className={styles.spacer} />}
      {/* On every view (UX5): the backend's state is not the chart's. */}
      <RunStatus short={chart} />
      <HealthBadge />
      {chart && <ChartLayoutMenu />}
      {chart && (
        <div className={`${styles.roomBar} ${styles.gives}`}>
          <LayoutMenu />
        </div>
      )}
      {/* While on it is the bar's mark that amounts are hidden (QW5): never out of the bar. */}
      <IconButton
        className={chart && !amountsHidden ? styles.spaciousOnly : ''}
        label="Hide amounts"
        tooltip={amountsHidden ? 'Your amounts are hidden: show them' : 'Hide your amounts'}
        shortcut="Alt+Shift+M"
        tooltipSide="bottom-end"
        text={amountsHidden && !chart ? 'Amounts hidden' : undefined}
        icon={amountsHidden ? <EyeOff size={ICON_SIZE} /> : <Eye size={ICON_SIZE} />}
        pressed={amountsHidden}
        onClick={toggleAmounts}
      />
      <IconButton
        className={chart ? styles.spaciousOnly : ''}
        label={isLightTheme(theme) ? 'Switch to dark theme' : 'Switch to light theme'}
        tooltipSide="bottom-end"
        icon={isLightTheme(theme) ? <Moon size={ICON_SIZE} /> : <Sun size={ICON_SIZE} />}
        onClick={toggleTheme}
      />
      <IconButton
        className={chart ? styles.spaciousOnly : ''}
        label="Show keyboard shortcuts"
        shortcut="?"
        tooltipSide="bottom-end"
        icon={<Keyboard size={ICON_SIZE} />}
        aria-haspopup="dialog"
        onClick={() => {
          openModal('shortcuts');
        }}
      />
      <IconButton
        className={chart ? styles.spaciousOnly : ''}
        label="Demo steps"
        tooltip="What waits for you to check"
        tooltipSide="bottom-end"
        icon={<ListChecks size={ICON_SIZE} />}
        onClick={toggleDemo}
      />
      <InboxButton />
      {/* On the chart below 1440 px it leaves the bar: the rail has its own button. */}
      <IconButton
        className={chart ? styles.spaciousOnly : ''}
        label="Claude chat"
        tooltip="Ask Claude about the app and your data"
        shortcut="Ctrl+/"
        tooltipSide="bottom-end"
        icon={<MessageSquare size={ICON_SIZE} />}
        onClick={() => {
          toggleChat(window.matchMedia(NARROW_QUERY).matches);
        }}
      />
      <IconButton
        label="Settings"
        tooltip="Open the settings of the app"
        tooltipSide="bottom-end"
        icon={<Settings size={ICON_SIZE} />}
        aria-haspopup="dialog"
        onClick={() => {
          openModal('settings');
        }}
      />
      <IconButton
        className={chart ? styles.wideOnly : ''}
        label={fullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}
        tooltipSide="bottom-end"
        icon={fullscreen ? <Minimize2 size={ICON_SIZE} /> : <Maximize2 size={ICON_SIZE} />}
        onClick={toggleFullscreen}
      />
      {chart && (
        <div className={styles.spaciousOnly}>
          <SnapshotMenu />
        </div>
      )}
      {chart && <MoreMenu />}
    </header>
  );
}
