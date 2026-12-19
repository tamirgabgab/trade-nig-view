import { useState } from 'react';

import { useAlertActions } from '../api/alerts.ts';
import { errorText } from '../api/client.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import { datesIn } from './calendar.ts';
import { format } from './formatNumber.ts';

interface Point {
  time: number | string;
  price: number;
}

/**
 * Alert my plan (DT7, ADR 0127): the drawing's stop and target and its flat-by time as three
 * alerts dated to the plan's day (the entry's trading day, or today's or the next one when it has
 * passed), in one click; their directions follow the drawing's side. All or none.
 */
export function AlertMyPlan({
  symbol,
  entry,
  target,
  stop,
  decimals,
}: {
  symbol: string;
  entry: Point;
  target: Point;
  stop: Point;
  decimals: number;
}) {
  const clock = useSettingsStore((s) => s.sessionClock);
  const lead = useSettingsStore((s) => s.alerts.flat_by_lead_min);
  const showToast = useUiStore((s) => s.showToast);
  const { plan } = useAlertActions();
  const [busy, setBusy] = useState(false);
  const run = () => {
    setBusy(true);
    plan({
      symbol,
      side: target.price > entry.price ? 'long' : 'short',
      stop: stop.price,
      target: target.price,
      entry_time: barSeconds(entry.time),
      flat_by: clock.flat_by,
      flat_by_time: clock.flat_by_time,
      lead_min: lead,
      stop_text: format(stop.price, 'price', { decimals }),
      target_text: format(target.price, 'price', { decimals }),
    })
      .then((made) => {
        const notes = made.notes.length > 0 ? ` ${made.notes.join(' ')}` : '';
        showToast(datesIn(`Alerts set for ${made.day}: the stop, the target and flat-by.${notes}`));
      })
      .catch((e: unknown) => {
        useUiStore.getState().showError(`The plan's alerts were not set: ${errorText(e)}`);
      })
      .finally(() => {
        setBusy(false);
      });
  };
  return (
    <Button
      onClick={run}
      disabled={busy || stop.price === target.price}
      title="Three alerts on the plan's day: the stop, the target and flat-by"
    >
      Alert my plan
    </Button>
  );
}
