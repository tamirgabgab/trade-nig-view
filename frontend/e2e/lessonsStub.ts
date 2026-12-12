import type { Page } from '@playwright/test';

/**
 * LP4's Lessons on a fixed journal answer: the e2e bars end before now, so a decision recorded
 * there stays open. Its numbers are the backend's own tests' (tests/api/test_journal_lessons.py);
 * the tags are the backend's examples. Used by lessons.spec.ts and the guide's screenshot.
 */
const BREAKOUT = 1;
const FOMO = 9;

function entry(id: string, symbol: string, tags: number[]) {
  return {
    id,
    decision: {
      time: 1_795_186_800,
      symbol,
      interval: '5m',
      adjusted: true,
      side: 'long',
      entry: 100,
      stop: 99,
      target: 102,
      h: 12,
      flat_by: null,
      immediate: true,
      reference: 100,
      decimals: 2,
      entered: true,
      confidence: 60,
      units: 10,
      note: `lesson ${id}`,
      odds: null,
      odds_missing: 'not run',
      size: { price: 100, units: 10, binding: null, kelly: null, reward_risk: 2, level: 'thin',
              cap: 0.25, fresh_price: 100, fresh_age_s: 5 }, // prettier-ignore
      check: { passed: true, reasons: [] },
      regime: { regime: null, hv_rank: null },
      session: { minutes_in: 30, minutes_left: 360, note: null },
      setup: null,
      history: null,
      broke: [],
    },
    outcome: { code: 'stop', both: false, fill_time: 1_795_187_100, fill_price: 100,
               exit_time: 1_795_188_000, exit_price: 99, r: -1, known_at: 1_795_188_300 }, // prettier-ignore
    notes: [],
    void: null,
    tags,
  };
}

const summary = (count: number, mean: number) => ({
  count, hits: 1, sided: count, hit: 1 / count, low: 0.05, high: 0.9, mean, total: mean * count,
}); // prettier-ignore
const diagram = { n: 0, brier: null, brier_constant: null, bins: [] };
const group = { decisions: 0, target: 0, stop: 0, neither: 0, not_filled: 0, open: 0, hit: null,
                low: null, high: null, mean_r: null }; // prettier-ignore

const JOURNAL = {
  entries: [entry('aaaaaaaaaaaa', 'AAPL', [BREAKOUT, FOMO]), entry('bbbbbbbbbbbb', 'MSFT', [])],
  user: diagram,
  paired_user: diagram,
  model: diagram,
  broke: group,
  kept: { ...group, decisions: 2, stop: 2, hit: 0, low: 0, high: 0.66, mean_r: -1 },
  skipped: group,
  lessons: {
    decisions: 2,
    tags: [
      { tag: BREAKOUT, count: 1, tagged: null, other: null, p: null, q: null, flag: null },
      { tag: FOMO, count: 6, tagged: summary(6, -0.5), other: summary(6, 0.8), p: 0.002,
        q: 0.02, flag: 'worse' }, // prettier-ignore
    ],
    hours: [{ weekday: 3, hour: 15, count: 2, mean: -1 }],
    days: [{ day: '2026-11-19', count: 1, total: -1, ids: ['aaaaaaaaaaaa'] }],
  },
};

export async function stubLessons(page: Page): Promise<void> {
  await page.route(
    (url) => url.pathname === '/api/journal',
    (route) =>
      route.request().method() === 'GET' ? route.fulfill({ json: JOURNAL }) : route.continue(),
  );
  await page.route('**/api/accounts/lessons*', (route) =>
    route.fulfill({
      json: {
        trades: 5,
        strategies: [{ strategy: 'ema-cross', count: 5, tagged: summary(5, 0.01), other: null,
                       p: null, q: null, flag: null }], // prettier-ignore
      },
    }),
  );
}
