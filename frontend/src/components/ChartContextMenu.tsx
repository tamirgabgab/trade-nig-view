import { useQueryClient } from '@tanstack/react-query';

import type { Alert } from '../api/alerts.ts';
import type { Bar } from '../api/bars.ts';
import { useLedgerHoldings } from '../api/ledger.ts';
import { useSymbols } from '../api/market.ts';
import { ALERTABLE } from '../drawings/alertLine.ts';
import { TOOL_LABELS } from '../drawings/manager.ts';
import { sellable } from '../portfolio/ledgerView.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useCursorStore } from '../store/cursorStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { useForecastOriginStore } from '../store/forecastOriginStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useStructureStore } from '../store/structureStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { ActionMenu, type MenuItem } from './ActionMenu.tsx';
import { deleteAlert, pauseAlert, priceRule } from './alertChanges.ts';
import { copyText } from './copyText.ts';
import { downloadChartBars, zonesOf } from './csvTables.ts';
import { defaultChartItems } from './defaultChartActions.ts';
import { atTick, formatPrice, priceDigits } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';
import { usePastOrigin } from './useChartForecast.ts';
import { CURSORS, placeCursor } from './useCursors.ts';
import type { OverlayAttrs } from './usePresence.ts';

interface ChartContextMenuProps {
  at: { x: number; y: number; price: number | null };
  decimals: number;
  /** The price alert whose line is under the click (QW3). */
  alert: Alert | null;
  /** The price under the click is the symbol's now: its own bars are shown, not a replay's. */
  live: boolean;
  /** The bar under the click (null: no bars). */
  bar: Bar['time'] | null;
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
  alert,
  live,
  bar,
  forecastBar,
  attrs,
  onClose,
  onResetView,
  slot,
}: ChartContextMenuProps) {
  const symbol = useChartStore((s) => s.symbol);
  const symbols = useSymbols().data;
  const interval = useChartStore((s) => s.interval);
  const cursorsPlaced = useCursorStore((s) => s.A !== null || s.B !== null);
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
  const openAlert = useUiStore((s) => s.openAlert);
  const client = useQueryClient();
  // A right click on a drawing selects it (DrawingManager): an alert on its line (LP5).
  const picked = useDrawingStore((s) =>
    s.tool === null ? s.drawings.find((d) => d.id === s.selectedId) : undefined,
  );

  const held = sellable(useLedgerHoldings().data?.holdings).some((h) => h.chart_symbol === symbol);

  const alertItems = (): MenuItem[] => {
    if (alert !== null) {
      const level = `alert at ${formatPrice(priceRule(alert)?.level ?? 0, decimals)}`;
      const change = (label: string, onSelect: () => void) => ({
        label: `${label} ${level}`,
        onSelect,
      });
      return [
        // A trade plan's alert keeps the plan's level.
        ...(alert.body.plan === true
          ? []
          : [
              change('Edit', () => {
                openAlert(alert);
              }),
            ]),
        change('Pause', () => {
          pauseAlert(client, alert);
        }),
        change('Delete', () => {
          deleteAlert(client, alert);
        }),
      ];
    }
    const { price } = at;
    const level = price === null ? 0 : atTick(price, decimals);
    if (!live || level <= 0) return [];
    return [
      {
        label: `Create alert at ${formatPrice(level, decimals)}`,
        onSelect: () => {
          openAlert(level);
        },
      },
    ];
  };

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
    ...alertItems(),
    ...(held
      ? [
          {
            label: `Simulate a sale of ${symbolName(symbol)}`,
            onSelect: () => {
              useUiStore.getState().openSale({ symbol });
            },
          },
        ]
      : []),
    { label: 'Reset chart view', onSelect: onResetView },
    {
      label: 'Find a condition',
      shortcut: 'Ctrl+F',
      onSelect: () => {
        useFindStore.getState().show(false);
      },
    },
    ...(bar === null
      ? []
      : CURSORS.map((name) => ({
          label: `Place cursor ${name} here`,
          onSelect: () => {
            placeCursor(name, bar);
          },
        }))),
    ...(cursorsPlaced
      ? [{ label: 'Remove the cursors', onSelect: useCursorStore.getState().clear }]
      : []),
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
    const copied = at.price.toFixed(priceDigits(decimals));
    items.push({
      label: `Copy price ${text}`,
      onSelect: () => {
        void copyText(copied, text);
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
        left: at.x,
        top: at.y,
      }}
    />
  );
}
