import {
  Baseline,
  ChartArea,
  ChartCandlestick,
  ChartLine,
  ChartNoAxesGantt,
  type LucideIcon,
} from 'lucide-react';

import {
  CHART_TYPES,
  chartTypeLabel,
  drawsLine,
  LINE_SOURCES,
  type ChartType,
} from '../chart/chartTypes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { ActionMenu } from './ActionMenu.tsx';
import { IconButton } from './IconButton.tsx';
import styles from './ActionMenu.module.css';
import { useMenuButton } from './useMenuButton.ts';

const ICONS: Record<ChartType, LucideIcon> = {
  candles: ChartCandlestick,
  hollow: ChartCandlestick,
  bars: ChartNoAxesGantt,
  line: ChartLine,
  area: ChartArea,
  heikin_ashi: ChartCandlestick,
  baseline: Baseline,
};

const ICON_SIZE = 18;

/**
 * Top-toolbar chart-type picker: a menu button with one radio item per chart type, then the bar
 * field a Line, Area or Baseline chart and its compared symbols draw.
 */
export function ChartTypeMenu() {
  const chartType = useChartStore((s) => s.chartType);
  const setChartType = useChartStore((s) => s.setChartType);
  const lineSource = useChartStore((s) => s.lineSource);
  const setLineSource = useChartStore((s) => s.setLineSource);
  const { open, setOpen, menu, wrapperRef, menuId, close } = useMenuButton();
  const Icon = ICONS[chartType];

  return (
    <div ref={wrapperRef} className={styles.wrapper}>
      <IconButton
        label={`Chart type: ${chartTypeLabel(chartType)}`}
        icon={<Icon size={ICON_SIZE} />}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => {
          setOpen(!open);
        }}
        onKeyDown={(event) => {
          if (!open && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
            event.preventDefault();
            setOpen(true);
          }
        }}
      />
      {menu.shown && (
        <ActionMenu
          key={menu.key}
          id={menuId}
          label="Chart type"
          attrs={menu.attrs}
          anchor={wrapperRef}
          initialActive={Math.max(
            CHART_TYPES.findIndex((t) => t.id === chartType),
            0,
          )}
          onClose={close}
          items={[
            ...CHART_TYPES.map((type) => {
              const ItemIcon = ICONS[type.id];
              return {
                label: type.label,
                radio: true,
                group: 'Type',
                checked: type.id === chartType,
                icon: <ItemIcon size={16} aria-hidden="true" />,
                onSelect: () => {
                  setChartType(type.id);
                },
              };
            }),
            ...LINE_SOURCES.map((source, i) => ({
              label: `Source: ${source.label}`,
              radio: true,
              group: 'Line source',
              checked: drawsLine(chartType) && source.id === lineSource,
              divider: i === 0,
              onSelect: () => {
                setLineSource(source.id);
                // Candles or bars draw every field: a source picked there turns them into a line.
                if (!drawsLine(chartType)) setChartType('line');
              },
            })),
          ]}
        />
      )}
    </div>
  );
}
