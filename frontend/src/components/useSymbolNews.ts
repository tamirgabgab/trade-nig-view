import { extendedHoursOn, isSecondInterval } from '../api/bars.ts';
import { useSymbols } from '../api/market.ts';
import { useNews } from '../api/news.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useReplayStore } from '../store/replayStore.ts';

/**
 * The charted symbol's headlines by bar as the News tab and the Desk's news step both ask for
 * them (E9, DT8): in a replay only what came out by the cursor; `at` is the bar a click picked.
 */
export function useSymbolNews(at: number | string | null) {
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const cursor = useReplayStore((s) => s.cursor);
  const extendedSetting = useChartStore((s) => s.extended);
  const info = useSymbols().data?.find((s) => s.symbol === symbol);
  const origin = replaying && cursor !== null ? barSeconds(cursor) : null;
  const news = useNews(
    isSecondInterval(interval)
      ? null
      : {
          symbol,
          interval,
          origin,
          at: at === null ? null : barSeconds(at),
          extended: extendedHoursOn(extendedSetting, interval, info?.hasExtendedHours === true),
        },
  );
  return { news, origin, info };
}
