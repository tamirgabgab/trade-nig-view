import type { Bar } from '../api/bars.ts';
import { useLedgerHoldings } from '../api/ledger.ts';
import { useSymbols } from '../api/market.ts';
import { ALERTABLE } from '../drawings/alertLine.ts';
import { TOOL_LABELS } from '../drawings/manager.ts';
import { sellable } from '../portfolio/ledgerView.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useForecastOriginStore } from '../store/forecastOriginStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useStructureStore } from '../store/structureStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { ActionMenu, type MenuItem } from './ActionMenu.tsx';
import { downloadChartBars, zonesOf } from './csvTables.ts';
import { defaultChartItems } from './defaultChartActions.ts';
import { formatPrice } from './formatNumber.ts';
import { usePastOrigin } from './useChartForecast.ts';
import type { OverlayAttrs } from './usePresence.ts';

/** Approximate menu size, to keep it inside the window near the right and bottom edges. */
const MENU_WIDTH = 200;
const MENU_HEIGHT = 320;

interface ChartContextMenuProps {
  at: { x: number; y: number; price: number | null };
  decimals: number;
  /** The past bar under the click a forecast can be made at (not the last bar, not in replay). */
  forecastBar: Bar['time'] | null;
  attrs: OverlayAttrs;
  onClose: () => void;
  onResetView: () => void;
  /** The chart's place in the grid: its own background (ER5). */
  slot: number;
}

/** Right-click menu on the chart. */
export function ChartContextMenu({
  at,
  decimals,
  forecastBar,
  attrs,
  onClose,
  onResetView,
  slot,
}: ChartContextMenuProps) {
  const symbol = useChartStore((s) => s.symbol);
  const symbols = useSymbols().data;
  const interval = useChartStore((s) => s.interval);
  const pastOrigin = usePastOrigin();
  const setOrigin = useForecastOriginStore((s) => s.setOrigin);
  const scaleMode = useChartStore((s) => s.scaleMode);
  const toggleScaleMode = useChartStore((s) => s.toggleScaleMode);
  const scaleLock = useUiStore((s) => s.scaleLock);
  const indicatorCount = useIndicatorStore((s) => s.instances.length);
  const openModal = useUiStore((s) => s.openModal);
  const requestSnapshot = useUiStore((s) => s.requestSnapshot);
  const showToast = useUiStore((s) => s.showToast);
  const openDrawingAlert = useUiStore((s) => s.openDrawingAlert);
  // A right click on a drawing selects it (DrawingManager): an alert on its line (LP5).
  const picked = useDrawingStore((s) =>
    s.tool === null ? s.drawings.find((d) => d.id === s.selectedId) : undefined,
  );

  const held = sellable(useLedgerHoldings().data?.holdings).some((h) => h.chart_symbol === symbol);

  const items: MenuItem[] = [
    ...(picked !== undefined && ALERTABLE.has(picked.type)
      ? [
          {
            label: `Add alert on ${TOOL_LABELS[picked.type]}`,
            onSelect: () => {
              openDrawingAlert(picked.id);
            },
          },
        ]
      : []),
    ...(held
      ? [
          {
            label: `Simulate a sale of ${symbol}`,
            onSelect: () => {
              useUiStore.getState().openSale({ symbol });
            },
          },
        ]
      : []),
    { label: 'Reset chart view', onSelect: onResetView },
    {
      label: 'Add indicator',
      shortcut: '/',
      onSelect: () => {
        openModal('indicators');
      },
    },
  ];
  // A forecast at a past bar: turn the forecast on and open its tab, which compares it with what
  // happened next.
  const forecastFrom = (time: Bar['time'] | null) => {
    setOrigin(time === null ? null : { symbol, interval, time });
    const structure = useStructureStore.getState();
    if (!structure.forecast) structure.toggleForecast();
    useUiStore.getState().openSidebar('forecast');
  };
  if (forecastBar !== null) {
    items.push({
      label: 'Forecast from this bar',
      divider: true,
      onSelect: () => {
        forecastFrom(forecastBar);
      },
    });
  }
  if (pastOrigin !== null) {
    items.push({
      label: 'Forecast from the last bar',
      divider: forecastBar === null,
      onSelect: () => {
        forecastFrom(null);
      },
    });
  }
  if (at.price !== null) {
    const text = formatPrice(at.price, decimals);
    // The clipboard gets a plain number (no separator or brackets), at the digits shown.
    // eslint-disable-next-line no-restricted-syntax -- a copied number, not display (ADR 0105)
    const copied = at.price.toFixed(decimals);
    items.push({
      label: `Copy price ${text}`,
      onSelect: () => {
        navigator.clipboard.writeText(copied).then(
          () => {
            showToast(`Copied ${text}`);
          },
          () => {
            useUiStore.getState().showError('Could not copy the price (clipboard not available)');
          },
        );
      },
    });
  }
  items.push(
    {
      label: 'Background of this chart…',
      onSelect: () => {
        useUiStore.getState().openChartBackdrop(slot);
      },
    },
    {
      label: 'Copy chart image',
      shortcut: 'Alt+S',
      onSelect: () => {
        requestSnapshot('copy');
      },
    },
    {
      label: 'Download CSV: bars',
      onSelect: () => {
        const why = downloadChartBars(useChartDataStore.getState().data, zonesOf(symbols));
        if (why !== null) showToast(why);
      },
    },
    {
      label: 'Logarithmic scale',
      disabled: scaleLock !== null,
      checked: scaleMode === 'log',
      divider: true,
      onSelect: () => {
        toggleScaleMode('log');
      },
    },
    {
      label: 'Percent scale',
      disabled: scaleLock !== null,
      checked: scaleMode === 'percent',
      onSelect: () => {
        toggleScaleMode('percent');
      },
    },
    {
      label: 'Indexed to 100 scale',
      disabled: scaleLock !== null,
      checked: scaleMode === 'indexed',
      onSelect: () => {
        toggleScaleMode('indexed');
      },
    },
    ...defaultChartItems(),
  );
  if (indicatorCount > 0) {
    items.push({
      label: 'Remove all indicators…',
      divider: true,
      onSelect: () => {
        openModal('removeIndicators');
      },
    });
  }

  return (
    <ActionMenu
      label="Chart"
      items={items}
      attrs={attrs}
      onClose={onClose}
      style={{
        position: 'fixed',
        left: Math.min(at.x, window.innerWidth - MENU_WIDTH),
        top: Math.min(at.y, window.innerHeight - MENU_HEIGHT),
      }}
    />
  );
}
