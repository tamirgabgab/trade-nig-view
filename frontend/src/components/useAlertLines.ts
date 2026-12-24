import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo } from 'react';

import { useAlerts, type Alert } from '../api/alerts.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { moveAlert, priceRule } from './alertChanges.ts';

const NONE: readonly Alert[] = [];

/**
 * `symbol`'s active price alerts as lines on `engine` (QW3, ADR 0251), while `on` (its own live
 * bars) and Settings › Chart's Alert lines say so; a line dragged moves its alert. Returns the
 * alert whose line is at a height of the window, for the chart's menu.
 */
export function useAlertLines(
  engine: ChartEngine | null,
  symbol: string,
  on: boolean,
): (clientY: number) => Alert | null {
  const client = useQueryClient();
  const shown = useSettingsStore((s) => s.chart.marks.alerts);
  // As the app's own poll reads them (`useAlertFirings`): no poll more for each chart.
  const all = useAlerts(false).data?.alerts;
  const alerts = useMemo(
    () =>
      on && shown
        ? (all ?? NONE).filter((a) => a.active && a.symbol === symbol && priceRule(a) !== null)
        : NONE,
    [all, on, shown, symbol],
  );
  useEffect(() => {
    if (engine === null) return;
    engine.alertLines.set(
      alerts.map((a) => ({
        id: a.id,
        level: priceRule(a)?.level ?? 0,
        fixed: a.body.plan === true,
      })),
      (id, level) => {
        const alert = alerts.find((a) => a.id === id);
        if (alert !== undefined) moveAlert(client, alert, level);
      },
    );
  }, [engine, alerts, client]);
  return (clientY) => {
    if (engine === null) return null;
    const id = engine.alertLines.at(clientY - engine.element().getBoundingClientRect().top);
    return alerts.find((a) => a.id === id) ?? null;
  };
}
