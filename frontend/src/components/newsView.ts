import { isRecord, type Schemas } from '../api/client.ts';
import type { NewsMove, NewsTag } from '../api/news.ts';
import { format } from './formatNumber.ts';

/**
 * News before the trade (DT8, ADR 0128): Settings › Day trading › News, and what the News tab
 * shows beside a headline (its move, MOVING, New). Information, not a recommendation.
 */
export type NewsKnobs = Required<Schemas['NewsSettings']>;

/** Every tag, in the backend's order (`app.data.news_tags.TAGS`). */
export const NEWS_TAGS: readonly NewsTag[] = [
  'earnings',
  'analyst',
  'legal',
  'deal',
  'capital',
  'people',
  'risk',
  'halt',
  'regulatory',
  'macro',
];

/** As the backend's defaults: MOVING at 3 %, every tag shown, the last 7 days, no chart marks,
 *  3 earnings headlines beside the date, the last 30 bars with headlines (DEF8). */
export const NEWS_DEFAULTS: NewsKnobs = {
  moving_pct: 3,
  tags: [...NEWS_TAGS],
  days_back: 7,
  marks: false,
  earnings_shown: 3,
  bars_listed: 30,
};

const whole = (v: unknown, lo: number, hi: number): v is number =>
  typeof v === 'number' && Number.isInteger(v) && v >= lo && v <= hi;

export function sanitizeNewsKnobs(v: unknown): NewsKnobs {
  const r = isRecord(v) ? v : {};
  const d = NEWS_DEFAULTS;
  const moving = r['moving_pct'];
  const days = r['days_back'];
  const tags = r['tags'];
  return {
    moving_pct: typeof moving === 'number' && moving > 0 && moving <= 100 ? moving : d.moving_pct,
    tags: Array.isArray(tags) ? NEWS_TAGS.filter((t) => tags.includes(t)) : [...NEWS_TAGS],
    days_back: whole(days, 1, 90) ? days : d.days_back,
    marks: r['marks'] === true,
    earnings_shown: whole(r['earnings_shown'], 1, 10) ? r['earnings_shown'] : d.earnings_shown,
    bars_listed: whole(r['bars_listed'], 5, 200) ? r['bars_listed'] : d.bars_listed,
  };
}

const DAY_S = 86_400;

/** A headline is New when it came after the newest one shown before (`seen`) and is recent. */
export const isNew = (time: number, seen: number | null, nowS: number, daysBack: number) =>
  time > (seen ?? 0) && time > nowS - daysBack * DAY_S;

/** MOVING: the day's move at least `pct` % either way. */
export const isMoving = (m: NewsMove | undefined, pct: number) =>
  m?.move !== undefined && m.move !== null && Math.abs(m.move) >= pct;

/** The move beside a headline: "+2.13% today, 30 s old", "−1.40% on its day", "not open yet". */
export function moveText(m: NewsMove | undefined): string | null {
  if (m === undefined) return null;
  if (m.state === 'not_open') return 'not open yet';
  if (m.move === null) return 'no price yet';
  const move = `${format(m.move, 'percent', { signed: true })} from yesterday’s close`;
  if (m.state === 'closed') return move;
  const age = m.age_s ?? 0;
  const old = age < 90 ? `${format(age, 'count')} s` : `${format(age / 60, 'count')} min`;
  return `${move}, ${old} old`;
}
