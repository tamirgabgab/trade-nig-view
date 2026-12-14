import { FOLLOW_UP_DEFAULTS } from '../store/notificationSettings.ts';
import { windowBars } from './tookIt.ts';

const plan = FOLLOW_UP_DEFAULTS.plan;

describe('TookItForm’s window for DT13 (NT4)', () => {
  it('counts a horizon in sessions in the interval’s bars, from 1 to 250', () => {
    expect(windowBars({ interval: '1D', plan: { ...plan, horizon: 10 } })).toBe(10);
    expect(windowBars({ interval: '5m', plan: { ...plan, horizon: 10 } })).toBe(10);
    expect(windowBars({ interval: '1h', plan: { ...plan, horizon: 3, by_days: true } })).toBe(21);
    expect(windowBars({ interval: '5m', plan: { ...plan, horizon: 2, by_days: true } })).toBe(156);
    expect(windowBars({ interval: '1m', plan: { ...plan, horizon: 2, by_days: true } })).toBe(250);
    expect(windowBars({ interval: '1D', plan: { ...plan, horizon: 400 } })).toBe(250);
  });
});
