import { extendedHoursOn, isSecondInterval } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { RANGE_LABEL, RANGES } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { TRADINGVIEW_URL } from './attribution.ts';
import styles from './BottomBar.module.css';
import { Clock } from './Clock.tsx';
import { GoToDate } from './GoToDate.tsx';
import { LiveBadge } from './LiveBadge.tsx';
import { SlidingPill } from './SlidingPill.tsx';

interface BottomBarProps {
  className?: string | undefined;
}

/** Bottom bar: visible-range buttons, go-to-date, clock, scale toggles, ADJ, ETH, SPR, API status. */
export function BottomBar({ className }: BottomBarProps) {
  const range = useChartStore((s) => s.range);
  const selectRange = useChartStore((s) => s.selectRange);
  const scaleMode = useChartStore((s) => s.scaleMode);
  const toggleScaleMode = useChartStore((s) => s.toggleScaleMode);
  const scaleLock = useUiStore((s) => s.scaleLock);
  const autoScale = useChartStore((s) => s.autoScale);
  const setAutoScale = useChartStore((s) => s.setAutoScale);
  const adjusted = useChartStore((s) => s.adjusted);
  const setAdjusted = useChartStore((s) => s.setAdjusted);
  const extended = useChartStore((s) => s.extended);
  const setExtended = useChartStore((s) => s.setExtended);
  const spread = useChartStore((s) => s.spread);
  const setSpread = useChartStore((s) => s.setSpread);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const ethHere = extendedHoursOn(true, interval, info?.hasExtendedHours === true);
  const spreadHere = isSecondInterval(interval) && info?.hasSeconds === true;
  // Range buttons switch the interval: locked during a bar replay.
  const locked = useReplayStore((s) => s.mode !== 'off');

  return (
    <footer className={[styles.bar, className].join(' ')} aria-label="Chart range and scale">
      <div role="group" aria-label="Visible range" className={styles.ranges}>
        <SlidingPill />
        {RANGES.map((id) => (
          <button
            key={id}
            type="button"
            className={styles.range}
            aria-pressed={range === id}
            aria-label={RANGE_LABEL[id]}
            title={locked ? 'Locked during bar replay' : RANGE_LABEL[id]}
            disabled={locked}
            onClick={() => {
              selectRange(id);
            }}
          >
            {id}
          </button>
        ))}
      </div>
      <span className={styles.separator} aria-hidden="true" />
      <GoToDate />
      <span className={styles.spacer} />
      <Clock />
      <span className={styles.separator} aria-hidden="true" />
      <button
        type="button"
        className={styles.range}
        aria-pressed={scaleMode === 'percent'}
        disabled={scaleLock !== null}
        aria-label="Percent scale"
        title={scaleLock ?? 'Percent scale'}
        onClick={() => {
          toggleScaleMode('percent');
        }}
      >
        %
      </button>
      <button
        type="button"
        className={styles.range}
        aria-pressed={scaleMode === 'indexed'}
        disabled={scaleLock !== null}
        aria-label="Indexed to 100 scale"
        title={scaleLock ?? 'Indexed to 100: the first visible bar is 100'}
        onClick={() => {
          toggleScaleMode('indexed');
        }}
      >
        100
      </button>
      <button
        type="button"
        className={styles.range}
        aria-pressed={scaleMode === 'log'}
        disabled={scaleLock !== null}
        aria-label="Logarithmic scale"
        title={scaleLock ?? 'Logarithmic scale'}
        onClick={() => {
          toggleScaleMode('log');
        }}
      >
        log
      </button>
      <button
        type="button"
        className={styles.range}
        aria-pressed={autoScale}
        aria-label="Auto-fit price scale"
        title="Auto-fit price scale"
        onClick={() => {
          setAutoScale(!autoScale);
        }}
      >
        auto
      </button>
      <button
        type="button"
        className={styles.range}
        aria-pressed={adjusted}
        aria-label="Adjust history for dividends"
        title="Adjust history for dividends"
        onClick={() => {
          setAdjusted(!adjusted);
        }}
      >
        ADJ
      </button>
      <button
        type="button"
        className={styles.range}
        aria-pressed={extended && ethHere}
        aria-label="Extended trading hours"
        title={
          ethHere
            ? 'Extended trading hours (04:00-20:00 New York); the hours outside the session are shaded'
            : 'Extended trading hours: US stocks and ETFs, 1m to 30m'
        }
        disabled={!ethHere}
        onClick={() => {
          setExtended(!extended);
        }}
      >
        ETH
      </button>
      <button
        type="button"
        className={styles.range}
        aria-pressed={spread && spreadHere}
        aria-label="Bid-ask spread pane"
        title={
          spreadHere
            ? 'Bid-ask spread pane: the time-weighted quoted spread of each bar (SIP quotes), in cents and bps'
            : 'Bid-ask spread pane: 1s to 30s bars of US stocks and ETFs (by time of day: Data quality)'
        }
        disabled={!spreadHere}
        onClick={() => {
          setSpread(!spread);
        }}
      >
        SPR
      </button>
      <span className={styles.separator} aria-hidden="true" />
      <LiveBadge />
      {/* The chart library's attribution, in place of a logo on every chart (ADR 0101). */}
      <a className={styles.credit} href={TRADINGVIEW_URL} target="_blank" rel="noreferrer">
        Charts by TradingView
      </a>
    </footer>
  );
}
