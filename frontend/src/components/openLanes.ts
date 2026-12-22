import { parseAlerts, type Alert } from '../api/alerts.ts';
import { apiGet, errorText } from '../api/client.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** Why a watcher has no Logic analyzer: its rule is a Python file. */
export const NO_LANES = 'A Python strategy has no rows to show as lanes';

/** A watcher's rule in the Logic analyzer (LK9), on the chart at its interval: on `symbol`, or on
 *  the chart's own when the watcher reads several. */
export function openWatcherLanes(alert: Alert, symbol: string | null): void {
  const rule = alert.body.rule;
  if (rule.kind !== 'watcher') return;
  const chart = useChartStore.getState();
  if (symbol !== null) chart.setSymbol(symbol);
  chart.setInterval(rule.interval);
  useLaneStore.getState().open({ kind: 'watcher', alertId: alert.id });
  useUiStore.getState().setView('chart');
}

/** The same from a Watch board row; a watcher saved since the alerts were read is read again. */
export function openRowLanes(
  known: Alert | undefined,
  row: { alert_id: string; symbol: string },
): void {
  if (known !== undefined) {
    openWatcherLanes(known, row.symbol);
    return;
  }
  apiGet('/alerts', parseAlerts).then(
    (fresh) => {
      const found = fresh.alerts.find((a) => a.id === row.alert_id);
      if (found !== undefined) openWatcherLanes(found, row.symbol);
    },
    (e: unknown) => {
      useUiStore.getState().showError(`The watcher could not be read: ${errorText(e)}`);
    },
  );
}
