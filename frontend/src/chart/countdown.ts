/**
 * The countdown to the last bar's close (DEF4, ADR 0125): a second label under the last price's
 * on the price axis, from 1m to 1D, only while the bar is open (none in a closed market; crypto
 * never closes). A series primitive's axis view: drawn by the chart, no DOM on the canvas.
 */
import type {
  ISeriesPrimitive,
  ISeriesPrimitiveAxisView,
  SeriesAttachedParameter,
} from 'lightweight-charts';

import type { Interval } from '../api/bars.ts';
import type { SymbolInfo } from '../api/market.ts';
import { isMarketOpen } from '../components/marketHours.ts';
import { intervalSeconds } from './syncTime.ts';
import { zoneOffsetSeconds } from './timeZone.ts';

const DAY = 86_400;
/** Futures and forex close the day at 17:00 exchange time. */
const SESSION_CLOSE = '17:00';
const US_CLOSE = '16:00';

type MarketInfo = Pick<SymbolInfo, 'timezone' | 'sessionStart' | 'type'> &
  Partial<Pick<SymbolInfo, 'cashHours' | 'fridayHours'>>;

function minutesOf(hhmm: string): number {
  const [h = 0, m = 0] = hhmm.split(':').map(Number);
  return h * 60 + m;
}

/**
 * The symbol's trading day (UTC midnight of its date, as a daily bar's time) and its close (UTC
 * seconds): today's, or tomorrow's from a futures evening session's start.
 */
function tradingDay(info: MarketInfo, now: number): { day: number; close: number } {
  const local = now + zoneOffsetSeconds(now, info.timezone);
  let day = Math.floor(local / DAY) * DAY;
  if (info.sessionStart !== null && local - day >= minutesOf(info.sessionStart) * 60) day += DAY;
  const friday = new Date(day * 1000).getUTCDay() === 5;
  const hours = (friday ? info.fridayHours : null) ?? info.cashHours ?? null;
  const close = info.sessionStart !== null ? SESSION_CLOSE : (hours?.split('-')[1] ?? US_CLOSE);
  const at = day + minutesOf(close) * 60;
  return { day, close: at - zoneOffsetSeconds(at, info.timezone) };
}

/**
 * When the last bar closes (UTC seconds), or null when it is not counted: a weekly or monthly
 * bar, a closed market, a daily bar of another day, or a bar already over. `lastStart` is the
 * last bar's start (UTC seconds; a daily bar's date at 00:00 UTC).
 */
export function barCloseAt(
  lastStart: number,
  interval: Interval,
  info: MarketInfo,
  now: number,
): number | null {
  const unit = interval.slice(-1);
  if (unit === 'W' || unit === 'M' || !isMarketOpen(info, new Date(now * 1000))) return null;
  const length = intervalSeconds(interval);
  const { day, close } =
    info.type === 'crypto'
      ? { day: Math.floor(now / DAY) * DAY, close: (Math.floor(now / DAY) + 1) * DAY }
      : tradingDay(info, now);
  if (unit === 'D' && lastStart !== day) return null;
  const end =
    unit === 'D'
      ? close
      : info.type === 'crypto'
        ? lastStart + length
        : Math.min(lastStart + length, close);
  return end > now ? end : null;
}

/** `mm:ss`, or `h:mm:ss` from an hour. */
export function formatCountdown(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const two = (n: number) => String(n).padStart(2, '0');
  const h = Math.floor(s / 3600);
  const rest = `${two(Math.floor((s % 3600) / 60))}:${two(s % 60)}`;
  return h > 0 ? `${String(h)}:${rest}` : rest;
}

/** The label: where the last price is, one label lower, in the last bar's colour. */
export interface CountdownLabel {
  y: number;
  text: string;
  color: string;
}

export class CountdownLayer implements ISeriesPrimitive {
  private requestUpdate: (() => void) | null = null;

  private readonly view: ISeriesPrimitiveAxisView = {
    coordinate: () => this.label()?.y ?? -100,
    text: () => this.label()?.text ?? '',
    textColor: () => '#ffffff',
    backColor: () => this.label()?.color ?? 'transparent',
    visible: () => this.label() !== null,
    tickVisible: () => false,
  };

  constructor(private readonly label: () => CountdownLabel | null) {}

  attached({ requestUpdate }: SeriesAttachedParameter): void {
    this.requestUpdate = requestUpdate;
  }

  detached(): void {
    this.requestUpdate = null;
  }

  priceAxisViews(): readonly ISeriesPrimitiveAxisView[] {
    return [this.view];
  }

  /** Draw the label again (each second while it counts). */
  update(): void {
    this.requestUpdate?.();
  }
}
