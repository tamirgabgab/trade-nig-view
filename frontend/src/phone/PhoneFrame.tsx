import {
  BellRing,
  Calendar,
  ChartCandlestick,
  CircleGauge,
  Ellipsis,
  Eye,
  EyeOff,
  LayoutGrid,
  Search,
  Sunrise,
  WalletCards,
  type LucideIcon,
} from 'lucide-react';
import { useEffect, useState } from 'react';

import type { Interval } from '../api/bars.ts';
import { IconButton } from '../components/IconButton.tsx';
import { InboxButton } from '../components/InboxButton.tsx';
import { INTERVALS, MINUTE_INTERVALS, SECOND_INTERVALS } from '../components/intervals.ts';
import { symbolName } from '../components/symbolName.ts';
import { useShownTheme } from '../components/useShownTheme.ts';
import { VIEW_NAME } from '../routes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { toggleAmounts, useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore, type View } from '../store/uiStore.ts';
import { Choices, type Choice } from './Choices.tsx';
import { Away } from './Away.tsx';
import { forget, useKeeping } from './kept.ts';
import styles from './Phone.module.css';

const ui = useUiStore.getState;

/** The bar's four views (the user's choice, 2027-01-01); More has the rest. */
const BAR: readonly (readonly [View, LucideIcon])[] = [
  ['today', Sunrise],
  ['portfolio', WalletCards],
  ['chart', ChartCandlestick],
  ['markets', LayoutGrid],
];

const MORE: readonly Choice[] = [
  [
    'Alerts',
    () => {
      ui().setView('alerts');
    },
    BellRing,
  ],
  [
    VIEW_NAME.calendar,
    () => {
      ui().setView('calendar');
    },
    Calendar,
  ],
  [
    VIEW_NAME.status,
    () => {
      ui().setView('status');
    },
    CircleGauge,
  ],
];

/**
 * The phone's frame (PH2, ADR 0321), in place of the top bar: a row with the view's name (the
 * chart's symbol and interval), the amounts' eye and the notifications, and a bar of four views and
 * More under the thumb. Loaded on the phone alone.
 */
export function PhoneFrame() {
  const view = useUiStore((s) => s.view);
  const hidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const [more, setMore] = useState(false);
  const theme = useShownTheme();
  // Android's status bar takes the page's colour.
  useEffect(() => {
    const meta =
      document.head.querySelector<HTMLMetaElement>('meta[name="theme-color"]') ??
      document.head.appendChild(
        Object.assign(document.createElement('meta'), { name: 'theme-color' }),
      );
    meta.content = getComputedStyle(document.documentElement).getPropertyValue('--color-bg').trim();
  }, [theme]);
  const inBar = BAR.some(([v]) => v === view);
  return (
    <>
      <header className={styles.top} data-chart={view === 'chart' || undefined}>
        {view === 'chart' ? <ChartTitle /> : <h1 className={styles.title}>{VIEW_NAME[view]}</h1>}
        <IconButton
          label="Hide amounts"
          tooltip={hidden ? 'Your amounts are hidden: show them' : 'Hide your amounts'}
          tooltipSide="bottom-end"
          icon={hidden ? <EyeOff size={20} /> : <Eye size={20} />}
          pressed={hidden}
          onClick={toggleAmounts}
        />
        <InboxButton />
        <Away />
      </header>
      <nav className={styles.nav} data-chart={view === 'chart' || undefined} aria-label="Views">
        {BAR.map(([to, Icon]) => (
          <button
            key={to}
            type="button"
            className={styles.item}
            aria-current={to === view ? 'page' : undefined}
            onClick={() => {
              if (to !== view) ui().setView(to);
            }}
          >
            <Icon size={22} aria-hidden="true" />
            {VIEW_NAME[to]}
          </button>
        ))}
        <button
          type="button"
          className={styles.item}
          aria-haspopup="dialog"
          aria-current={inBar ? undefined : 'page'}
          onClick={() => {
            setMore(true);
          }}
        >
          <Ellipsis size={22} aria-hidden="true" />
          More
        </button>
      </nav>
      {more && (
        <Choices
          title="More"
          choices={MORE}
          onClose={() => {
            setMore(false);
          }}
        >
          <Keeping />
        </Choices>
      )}
    </>
  );
}

/** Whether what is read is kept (PH4). Turned off, what was kept is deleted at once. */
function Keeping() {
  const on = useKeeping((s) => s.on);
  return (
    <label className={`${styles.choice} ${styles.keep}`}>
      <input
        type="checkbox"
        checked={on}
        onChange={() => {
          useKeeping.setState({ on: !on });
          if (on) forget().catch(() => undefined); // no store in this browser: nothing was kept
        }}
      />
      <span>
        Keep what I read
        <small>For seven days on this phone, amounts too, for when the computer is off</small>
      </span>
    </label>
  );
}

/** The chart's symbol, which opens the search, and its interval. */
function ChartTitle() {
  const symbol = symbolName(useChartStore((s) => s.symbol));
  const interval = useChartStore((s) => s.interval);
  const setInterval = useChartStore((s) => s.setInterval);
  return (
    <div className={styles.chart}>
      <button
        type="button"
        className={styles.symbol}
        aria-label={`Symbol search: ${symbol}`}
        aria-haspopup="dialog"
        onClick={() => {
          ui().openModal('symbols');
        }}
      >
        <Search size={18} aria-hidden="true" />
        {symbol}
      </button>
      <select
        aria-label="Interval"
        value={interval}
        onChange={(event) => {
          setInterval(event.target.value as Interval);
        }}
      >
        {[
          ...SECOND_INTERVALS.filter((i) => i.interval === interval), // the saved layout's
          ...MINUTE_INTERVALS,
          ...INTERVALS,
        ].map((i) => (
          <option key={i.interval} value={i.interval}>
            {i.label}
          </option>
        ))}
      </select>
    </div>
  );
}
