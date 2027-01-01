import { ChartLine, List } from 'lucide-react';
import { useEffect, useState } from 'react';

import { RANGE_LABEL, RANGES } from '../chart/visibleRange.ts';
import { TRADINGVIEW_URL } from '../components/attribution.ts';
import { GoToDate } from '../components/GoToDate.tsx';
import { IconButton } from '../components/IconButton.tsx';
import { ModalShell } from '../components/ModalShell.tsx';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Phone.module.css';
import { PHONE_INDICATORS, toggleIndicator } from './phoneIndicators.ts';

/** Under the phone's chart (PH3), in place of the computer's bottom bar: the watchlists, the
 *  indicators and the ranges, which scroll. */
export function PhoneChartBar({ className }: { className: string | undefined }) {
  const range = useChartStore((s) => s.range);
  const selectRange = useChartStore((s) => s.selectRange);
  const instances = useIndicatorStore((s) => s.instances);
  const [choosing, setChoosing] = useState(false);
  // A finger on the price axis stretches it; another symbol, interval or range fits it again, as
  // no button here would.
  const shownBars = useChartStore(
    (s) => `${s.symbol} ${s.interval} ${String(s.rangeRequest?.seq)}`,
  );
  useEffect(() => {
    useChartStore.getState().setAutoScale(true);
  }, [shownBars]);
  const shown = (uid: string) => instances.some((i) => i.uid === uid);
  return (
    <>
      <footer className={[styles.bar, className].join(' ')} aria-label="Chart range">
        <IconButton
          label="Watchlists"
          tooltipSide="top"
          aria-haspopup="dialog"
          icon={<List size={20} />}
          onClick={() => {
            useUiStore.getState().openSidebar('watchlist');
          }}
        />
        <IconButton
          label="Indicators"
          tooltipSide="top"
          aria-haspopup="dialog"
          pressed={instances.length > 0}
          icon={<ChartLine size={20} />}
          onClick={() => {
            setChoosing(true);
          }}
        />
        <GoToDate />
        <div role="group" aria-label="Visible range" className={styles.ranges}>
          {RANGES.map((id) => (
            <button
              key={id}
              type="button"
              aria-pressed={range === id}
              aria-label={RANGE_LABEL[id]}
              onClick={() => {
                selectRange(id);
              }}
            >
              {id}
            </button>
          ))}
          {/* The chart library's licence (ADR 0101): on every chart's page. */}
          <a href={TRADINGVIEW_URL} target="_blank" rel="noreferrer">
            Charts by TradingView
          </a>
        </div>
      </footer>
      {choosing && (
        <ModalShell
          title="Indicators"
          className={styles.sheet}
          onClose={() => {
            setChoosing(false);
          }}
        >
          <ul className={styles.choices}>
            {PHONE_INDICATORS.map(({ name, pane, instance: { uid } }) => (
              <li key={uid}>
                <label className={styles.choice}>
                  <input
                    type="checkbox"
                    checked={shown(uid)}
                    onChange={() => {
                      toggleIndicator(uid);
                    }}
                  />
                  {name}
                  {pane && <small>under the price, one at a time</small>}
                </label>
              </li>
            ))}
          </ul>
        </ModalShell>
      )}
    </>
  );
}
