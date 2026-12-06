import { useEffect } from 'react';

import { useIndicatorList } from '../api/indicators.ts';
import { checkedAgainst } from '../store/chartDefaults.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { whenSettingsLoaded } from '../store/settingsSync.ts';

/**
 * The default chart against the registry once it is read, and again when the default chart
 * changes (DEF4, ADR 0125): an indicator, param or style the registry no longer has, or a value
 * out of its limits, is dropped quietly (the user's answer) and the clean one saved. Only once
 * app.db's document is read: a change before it would win over a newer default chart there.
 */
export function useDefaultChartCheck(): void {
  const registry = useIndicatorList().data;
  const dc = useSettingsStore((s) => s.chart.defaultChart);
  useEffect(() => {
    if (registry === undefined || dc === null) return;
    let gone = false;
    void whenSettingsLoaded().then(() => {
      const { chart, set } = useSettingsStore.getState();
      if (gone || chart.defaultChart === null) return;
      const checked = checkedAgainst(chart.defaultChart, registry);
      if (checked !== chart.defaultChart) set({ chart: { ...chart, defaultChart: checked } });
    });
    return () => {
      gone = true;
    };
  }, [registry, dc]);
}
