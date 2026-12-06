import { setupHistoryBody } from '../test/setupHistoryBody.ts';
import {
  ageText,
  CHECK_DEFAULTS,
  edgeOf,
  sanitizeCheck,
  sanitizeSizing,
  SIZING_DEFAULTS,
} from './sizingView.ts';

it('keeps valid sizing and falls back on a bad field or a ladder out of order', () => {
  expect(sanitizeSizing(undefined)).toEqual(SIZING_DEFAULTS);
  expect(sanitizeSizing({ ...SIZING_DEFAULTS, max_loss_usd: 80, cash: null })).toMatchObject({
    max_loss_usd: 80,
    cash: null,
  });
  expect(sanitizeSizing({ ...SIZING_DEFAULTS, account: -1, kelly_fraction: 2 })).toMatchObject({
    account: 10_000,
    kelly_fraction: 0.5,
  });
  const swapped = sanitizeSizing({ ...SIZING_DEFAULTS, moderate_n: 500, cap_thin: 0.9 });
  expect(swapped.moderate_n).toBe(30);
  expect(swapped.cap_thin).toBe(0.25);
});

it('keeps a window that starts before it ends', () => {
  expect(sanitizeCheck(undefined)).toEqual(CHECK_DEFAULTS);
  expect(sanitizeCheck({ window_start: '10:00', window_end: '09:00' })).toMatchObject({
    window_start: '09:45',
    window_end: '15:30',
  });
  expect(sanitizeCheck({ trades_a_day: null, day_loss_usd: 250 })).toMatchObject({
    trades_a_day: null,
    day_loss_usd: 250,
  });
});

it('reads a History Run’s groups for Kelly and the ladder', () => {
  const h = setupHistoryBody();
  expect(edgeOf(h)).toEqual({
    target: h.all.target,
    stop: h.all.stop,
    neither: h.all.neither,
    low: h.all.ci[0],
    high: h.all.ci[1],
    win: h.all.win_net,
    loss: h.all.loss_net,
    recent_target: h.recent.target,
    recent_stop: h.recent.stop,
  });
});

it('says a price’s age in its unit', () => {
  expect(ageText(30)).toBe('30 s old');
  expect(ageText(600)).toBe('10 min old');
  expect(ageText(7200)).toBe('2 h old');
  expect(ageText(3 * 86_400)).toBe('3 days old');
});
