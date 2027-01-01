import { DEFAULT_CHART_TYPE } from '../chart/chartTypes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore, type IndicatorInstance } from '../store/indicatorStore.ts';
import { useWorkspaceStore } from '../store/workspaceStore.ts';

/** An average in a colour of its own: two of one kind would share the registry's. */
const average = (id: 'ema' | 'sma', length: number, color: string): IndicatorInstance => ({
  uid: `phone-${id}-${String(length)}`,
  id,
  params: { length },
  styles: { ma: { color, lineWidth: 2 } },
  visible: true,
});
const plain = (id: string): IndicatorInstance => ({
  uid: `phone-${id}`,
  id,
  params: {},
  styles: {},
  visible: true,
});

/** What the phone's chart can show over its bars and volume (the user's choice, 2027-01-01). */
export const PHONE_INDICATORS: readonly {
  name: string;
  /** Under the price, where there is room for one. */
  pane: boolean;
  instance: IndicatorInstance;
}[] = [
  { name: 'EMA 20', pane: false, instance: average('ema', 20, '#e0930f') },
  { name: 'EMA 50', pane: false, instance: average('ema', 50, '#ab47bc') },
  { name: 'SMA 200', pane: false, instance: average('sma', 200, '#0097a7') },
  { name: 'Bollinger Bands', pane: false, instance: plain('bb') },
  { name: 'RSI', pane: true, instance: plain('rsi') },
  { name: 'MACD', pane: true, instance: plain('macd') },
];

const ofPhone = (uid: string) => PHONE_INDICATORS.find((p) => p.instance.uid === uid);

/** Turn one on or off; the other pane closes. */
export function toggleIndicator(uid: string): void {
  const chosen = ofPhone(uid);
  if (chosen === undefined) return;
  useIndicatorStore.setState(({ instances }) => ({
    instances: instances.some((i) => i.uid === uid)
      ? instances.filter((i) => i.uid !== uid)
      : [...instances.filter((i) => !(chosen.pane && ofPhone(i.uid)?.pane)), chosen.instance],
  }));
}

/**
 * The phone's chart is its own (PH3, ADR 0322): one chart of candles with its volume and what was
 * turned on here. The symbol and the interval are the last ones; what an earlier round or an
 * old page left from the computer's layout is dropped.
 */
export function startPhoneChart(): void {
  useWorkspaceStore.setState({ grid: '1x1', active: 0 });
  useChartStore.setState({
    chartType: DEFAULT_CHART_TYPE,
    scaleMode: 'normal',
    autoScale: true,
    adjusted: true,
    extended: false,
    spread: false,
    compare: [],
    periods: [],
    equityCompare: null,
    backdrop: null,
  });
  useIndicatorStore.setState(({ instances }) => ({
    instances: instances.filter((i) => ofPhone(i.uid) !== undefined),
  }));
}
