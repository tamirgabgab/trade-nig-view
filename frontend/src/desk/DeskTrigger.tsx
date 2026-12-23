import { useMutation } from '@tanstack/react-query';

import { errorText } from '../api/client.ts';
import type { ScanResult, ScanRow } from '../api/scan.ts';
import { fetchExits } from '../api/tradeExits.ts';
import { Button } from '../components/Button.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { flatByOf } from '../components/exitRulesView.ts';
import panel from '../components/ForecastPanel.module.css';
import { format } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { ageText } from '../components/sizingView.ts';
import { symbolName } from '../components/symbolName.ts';
import { newDrawing } from '../drawings/manager.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';

const BAR_S = 300; // the scan reads 5m bars

/**
 * The Desk's trigger step (DT14, ADR 0135): the scan row of the charted symbol, and Draw the plan,
 * which puts a Trade plan drawing on a 5m chart from that row. The entry is the last closed bar's
 * close; the stop and the target are the exit rules' own answer (DT3: the opening-range rule and
 * Settings' target R), so a plan they refuse is not drawn. Nothing is computed here.
 */
export function DeskTrigger({
  row,
  scan,
  replay,
}: {
  row: ScanRow | null;
  scan: ScanResult | null;
  replay: boolean;
}) {
  const symbol = useChartStore((s) => s.symbol);
  const adjusted = useChartStore((s) => s.adjusted);
  const decimals = useChartDataStore((s) => s.data?.decimals ?? 2);
  const loaded = useDrawingStore((s) => s.symbol === symbol);
  const minutes = useSettingsStore((s) => s.scan.minutes);
  const exits = useSettingsStore((s) => s.exits);
  const clock = useSettingsStore((s) => s.sessionClock);
  const mine = useMyDefaults((s) => s.exits);
  const showToast = useUiStore((s) => s.showToast);
  const price = (x: number | null) => format(x, 'price', { decimals });

  const draw = useMutation({
    mutationFn: async () => {
      if (row?.last == null || row.last_time == null || scan === null) throw new Error('no row');
      const { last, last_time: time } = row;
      const sign = row.side === 'long' ? 1 : -1;
      const ex = await fetchExits({
        symbol,
        interval: '5m',
        adjusted,
        time,
        entry: last,
        // Stand-ins that only say the side: the rule sets the stop, the R the target.
        target: last * (1 + sign * 0.01),
        stop: last * (1 - sign * 0.01),
        cursor: null,
        rule: mine?.rule === 'range_edge' ? 'range_edge' : 'range_mid',
        minutes,
        percent: 1,
        k: 2,
        price: null,
        targetR: exits.target_r,
        targetPrice: null,
        flatBy: flatByOf(clock),
        spreadMultiple: exits.spread_multiple,
      });
      if (ex.refusals.length > 0) return ex;
      const chart = useChartStore.getState();
      if (chart.symbol !== symbol) return ex; // the chart moved on while the rule was read
      if (chart.interval !== '5m') chart.setInterval('5m');
      const id = crypto.randomUUID();
      const drawings = useDrawingStore.getState();
      drawings.add(
        newDrawing(
          'trade_plan',
          [
            { time, price: last },
            // The box runs to the entry window's end; its width is the holding time.
            { time: Math.max(scan.window_end, time + BAR_S), price: ex.target },
            { time, price: ex.stop },
          ],
          id,
          {},
          drawings.lastStyle,
        ),
      );
      drawings.select(id);
      showToast(
        `Drawn on 5m: ${row.side} from ${price(last)}, stop ${price(ex.stop)}, target ${price(ex.target)}. Move it as you like.`,
      );
      return ex;
    },
  });
  const blocked = replay
    ? 'The scan is of today, not of the replay'
    : row === null
      ? `No scan row for ${symbolName(symbol)}`
      : row.last === null || row.last_time === null
        ? 'The row has no closed bar today'
        : !loaded
          ? 'The drawings are loading'
          : undefined;

  return (
    <section className={panel.section}>
      {row !== null && row.last !== null && (
        <p className={panel.summary}>
          {row.display} {row.side}:{' '}
          {row.trigger_time !== null && row.trigger_price !== null ? (
            <>
              matched the rule at {price(row.trigger_price)} (<EventTime time={row.trigger_time} />
              ), not a buy.
            </>
          ) : (
            <>no close beyond the range yet.</>
          )}{' '}
          Level {price(row.level)}; last close {price(row.last)}
          {row.age_s !== null && `, ${ageText(row.age_s)}`}.
        </p>
      )}
      <Button
        variant="primary"
        disabled={blocked !== undefined || draw.isPending}
        title={blocked}
        onClick={() => {
          draw.mutate();
        }}
      >
        Draw the plan
      </Button>
      {blocked !== undefined && <p className={panel.note}>{blocked}.</p>}
      {draw.isError && (
        <p className={panel.empty} role="alert">
          Not drawn: {errorText(draw.error)}
        </p>
      )}
      {draw.data !== undefined && draw.data.refusals.length > 0 && (
        <ul className={panel.summary} role="alert" aria-label="Why it is not drawn">
          {draw.data.refusals.map((x) => (
            <li key={x.code}>
              {x.reason} {x.fix}
            </li>
          ))}
        </ul>
      )}
      <p className={panel.note}>
        Draw the plan: the entry at the last closed 5m bar’s close, the stop by the{' '}
        {format(minutes, 'count')}-minute opening range and the target at{' '}
        {format(exits.target_r, 'ratio')} R (Settings, Day trading), to the entry window’s end. A
        plan, not a guarantee (<LearnLink target="day-trade-desk">how the desk works</LearnLink>).
      </p>
    </section>
  );
}
