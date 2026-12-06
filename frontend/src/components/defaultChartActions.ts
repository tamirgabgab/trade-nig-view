import { defaultChartOf, type DefaultChart } from '../store/chartDefaults.ts';
import { chartSettings, useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';

function setDefaultChart(dc: DefaultChart | null): void {
  const settings = useSettingsStore.getState();
  settings.set({ chart: { ...settings.chart, defaultChart: dc } });
}

/** The default chart, with Undo in the message (DEF4): `dc`, or null for the app's default. */
function replaceDefaultChart(dc: DefaultChart | null, message: string): void {
  const before = useSettingsStore.getState().chart.defaultChart;
  setDefaultChart(dc);
  useUiStore.getState().showToast(message, () => {
    setDefaultChart(before);
  });
}

/** "Save as default chart" (chart menu, Layout menu, Settings › Chart): the active chart's
 *  indicators, type, source, scale and interval are what a new chart opens with. */
export function saveDefaultChart(): void {
  replaceDefaultChart(
    defaultChartOf(chartSettings(useChartStore.getState()), useIndicatorStore.getState().instances),
    'Saved as the default chart: a new chart opens with it.',
  );
}

/** "Reset default chart": a new chart opens as before DEF4 (asks first under Always). */
export function resetDefaultChart(): void {
  askFirst({
    title: 'Reset the default chart?',
    message: 'A new chart opens like the active one again; Undo in the next message puts it back.',
    confirmLabel: 'Reset default chart',
    run: () => {
      replaceDefaultChart(null, 'The default chart is back to the app’s default.');
    },
  });
}

/** The two actions as menu items (Reset only while there is a default chart). */
export function defaultChartItems(divider = true) {
  const saved = useSettingsStore.getState().chart.defaultChart !== null;
  return [
    { label: 'Save as default chart', divider, onSelect: saveDefaultChart },
    ...(saved ? [{ label: 'Reset default chart', onSelect: resetDefaultChart }] : []),
  ];
}
