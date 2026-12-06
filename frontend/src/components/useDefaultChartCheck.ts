import { useEffect } from 'react';

import { useIndicatorList } from '../api/indicators.ts';
import { checkedAgainst } from '../store/chartDefaults.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

/**
 * The default chart against the registry once it is read, and again when the default chart
 * changes (DEF4, ADR 0124): an indicator, param or style the registry no longer has, or a value
 * out of its limits, is dropped quietly (the user's answer) and the clean one saved.
 */
export function useDefaultChartCheck(): void {
  const registry = useIndicatorList().data;
  const dc = useSettingsStore((s) => s.chart.defaultChart);
  useEffect(() => {
    if (registry === undefined || dc === null) return;
    const checked = checkedAgainst(dc, registry);
    if (checked === dc) return;
    const { chart, set } = useSettingsStore.getState();
    set({ chart: { ...chart, defaultChart: checked } });
  }, [registry, dc]);
}
