import { describe, expect, it } from 'vitest';

import {
  isMoving,
  isNew,
  moveText,
  NEWS_DEFAULTS,
  NEWS_TAGS,
  sanitizeNewsKnobs,
} from './newsView.ts';

const DAY = 86_400;

describe('sanitizeNewsKnobs', () => {
  it('keeps what is valid and puts the default for the rest', () => {
    expect(sanitizeNewsKnobs(undefined)).toEqual(NEWS_DEFAULTS);
    expect(sanitizeNewsKnobs({ moving_pct: 5, days_back: 3, tags: ['macro', 'gossip', 'halt'] }))
      .toEqual({ ...NEWS_DEFAULTS, moving_pct: 5, days_back: 3, tags: ['halt', 'macro'] }); // prettier-ignore
    expect(sanitizeNewsKnobs({ moving_pct: 0, days_back: 2.5, tags: 'all' })).toEqual({
      ...NEWS_DEFAULTS,
      tags: [...NEWS_TAGS],
    });
    // DEF8: the marks, the earnings headlines shown and the bars listed.
    expect(sanitizeNewsKnobs({ marks: true, earnings_shown: 5, bars_listed: 60 })).toEqual({
      ...NEWS_DEFAULTS,
      marks: true,
      earnings_shown: 5,
      bars_listed: 60,
    });
    expect(sanitizeNewsKnobs({ marks: 'yes', earnings_shown: 2.5, bars_listed: 500 })).toEqual(
      NEWS_DEFAULTS,
    );
  });
});

describe('isNew', () => {
  const now = 100 * DAY;
  it('is after the time seen before and within the days back', () => {
    expect(isNew(now - DAY, now - 2 * DAY, now, 7)).toBe(true);
    expect(isNew(now - 2 * DAY, now - 2 * DAY, now, 7)).toBe(false); // the one seen itself
    expect(isNew(now - 8 * DAY, null, now, 7)).toBe(false); // never looked, but too old
    expect(isNew(now - 6 * DAY, null, now, 7)).toBe(true);
  });
});

describe('the move', () => {
  const closed = { day: '2026-11-20', move: -3, state: 'closed', age_s: null } as const;
  it('is MOVING at the threshold either way', () => {
    expect(isMoving(closed, 3)).toBe(true);
    expect(isMoving({ ...closed, move: 2.99 }, 3)).toBe(false);
    expect(isMoving({ ...closed, move: null, state: 'not_open' }, 3)).toBe(false);
    expect(isMoving(undefined, 3)).toBe(false);
  });

  it('says the move, its age while open, or why there is none', () => {
    expect(moveText(closed)).toBe('−3.00% from yesterday’s close');
    expect(moveText({ ...closed, move: 1.5, state: 'live', age_s: 30 })).toBe(
      '+1.50% from yesterday’s close, 30 s old',
    );
    expect(moveText({ ...closed, move: 1.5, state: 'live', age_s: 300 })).toBe(
      '+1.50% from yesterday’s close, 5 min old',
    );
    expect(moveText({ ...closed, move: null, state: 'not_open' })).toBe('not open yet');
    expect(moveText({ ...closed, move: null, state: 'no_price' })).toBe('no price yet');
    expect(moveText(undefined)).toBeNull();
  });
});
