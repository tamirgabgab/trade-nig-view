import { useLedgerHoldings } from '../api/ledger.ts';
import { symbolLine, useSymbolQuote, type SymbolInfo } from '../api/market.ts';
import { isSynthetic } from '../api/synthetic.ts';
import { useWallChart } from '../api/wall.ts';
import { eventText } from '../calendar/events.ts';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { EquityBadge } from '../components/EquityBadge.tsx';
import { direction, formatPrice } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { MarketStatus } from '../components/MarketStatus.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { SyntheticBadge } from '../components/SyntheticBadge.tsx';
import { useSymbolEvents } from '../components/useSymbolEvents.ts';
import day from '../day/Day.module.css';
import { Explained } from '../explain/Explained.tsx';
import { QuoteChange } from '../explain/QuoteChange.tsx';
import { useQuoteFacts } from '../explain/useQuoteFacts.ts';
import { signedPercent } from '../research/format.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { WALL_RANGES, type WallRange } from '../store/wallStore.ts';
import today from '../today/Today.module.css';
import { WallDrawing } from '../wall/WallDrawing.tsx';
import { averageCosts, spanOf } from '../wall/wallView.ts';
import styles from './Symbol.module.css';

const RANGES = WALL_RANGES.map((value) => ({ value, label: value }));

/** The symbol's name, price and next event, and the Wall's chart of it with the average cost (never
 *  with the amounts hidden); a click on it opens the chart. */
export function SymbolTop({
  info,
  range,
  onRange,
}: {
  info: SymbolInfo;
  range: WallRange;
  onRange: (range: WallRange) => void;
}) {
  const { symbol, display, decimals } = info;
  const quote = useSymbolQuote(symbol).data;
  const facts = useQuoteFacts(info, quote);
  const { events, none } = useSymbolEvents(info);
  const { data: chart, error } = useWallChart(symbol, range, true);
  const hidden = useSettingsStore((s) => s.privacy.hide_amounts);
  const holdings = useLedgerHoldings().data?.holdings;
  const cost = hidden ? undefined : averageCosts(holdings ?? [], () => info.currency).get(symbol);
  const line = symbolLine(info);
  const span = chart === undefined ? null : spanOf(chart, null);
  const next = events[0];
  const missing =
    chart?.pending === true ? 'Downloading its history…' : (chart?.error ?? error?.message);
  return (
    <Card
      className={styles.top}
      title={
        <span aria-live="polite">
          {display} · {info.name}
        </span>
      }
      actions={<SegmentedControl label="Range" options={RANGES} value={range} onChange={onRange} />}
    >
      <div className={styles.facts}>
        <div>
          <p className={day.made}>
            <Explained of={facts.last} value={quote?.last}>
              {quote?.last == null ? '—' : formatPrice(quote.last, decimals)}
            </Explained>{' '}
            <span className={today.muted}>{info.currency}</span>{' '}
            {quote?.change != null && quote.changePct !== null && (
              <span data-dir={direction(quote.change)}>
                <QuoteChange info={info} quote={quote} />
              </span>
            )}
          </p>
          <p className={styles.badges}>
            {isSynthetic(info) ? <SyntheticBadge /> : <MarketStatus info={info} />}
            <EquityBadge symbol={symbol} />
            <span>{info.exchange}</span>
          </p>
          {line !== null && <p className={day.note}>{line}</p>}
          <p className={styles.next}>
            Next: {next === undefined ? none : `${formatDay(next.date)}, ${eventText(next)}`}
          </p>
        </div>
        <div>
          <button
            type="button"
            className={styles.chart}
            aria-label={`Open ${display} on the chart`}
            onClick={() => {
              useChartStore.getState().setSymbol(symbol);
              useUiStore.getState().setView('chart');
            }}
          >
            {chart !== undefined && span !== null && (
              <WallDrawing chart={chart} span={span} common={false} cost={cost} />
            )}
            {missing !== undefined && <span>{missing}</span>}
          </button>
          <p className={day.note}>
            {chart?.since == null ? `${range} ` : `Since ${formatDay(chart.since)} `}
            <Gain value={chart?.change} text={signedPercent(chart?.change ?? null)} />
            {cost !== undefined && ' · Cost: your average cost, over all your accounts'}
          </p>
        </div>
      </div>
    </Card>
  );
}
