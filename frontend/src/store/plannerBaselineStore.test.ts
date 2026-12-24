import { afterEach, expect, it } from 'vitest';

import { sanitizeBaselines, usePlannerBaselineStore } from './plannerBaselineStore.ts';

const RUN = { day: '2026-12-24', values: [371_628.59, 183_128.59, null, 290_315.66], rate: 3.65 };

afterEach(() => {
  usePlannerBaselineStore.setState({ kept: {} });
});

it('keeps one run a tab and an option, until it is cleared (UI1)', () => {
  const { set } = usePlannerBaselineStore.getState();
  set('market:a', RUN);
  set('home:b', { ...RUN, day: '2026-12-25' });
  expect(usePlannerBaselineStore.getState().kept).toMatchObject({
    'market:a': RUN,
    'home:b': { day: '2026-12-25' },
  });
  set('market:a', null);
  expect(usePlannerBaselineStore.getState().kept['market:a']).toBeUndefined();
  expect(usePlannerBaselineStore.getState().kept['home:b']).toBeDefined();
});

it('keeps what another window kept since', () => {
  const key = 'chartlab.planner-baseline';
  localStorage.setItem(key, JSON.stringify({ state: { kept: { 'home:a': RUN } }, version: 1 }));
  usePlannerBaselineStore.getState().set('market:a', RUN);
  const stored = JSON.parse(localStorage.getItem(key) ?? '{}') as { state: unknown };
  expect(stored.state).toEqual({ kept: { 'home:a': RUN, 'market:a': RUN } });
});

it('drops from storage what is not a whole run of a known tab and option', () => {
  const read = (kept: unknown) => sanitizeBaselines({ kept });
  expect(read({ 'market:a': RUN })).toEqual({ 'market:a': RUN });
  expect(read({ 'withdraw:a': RUN, 'market:z': RUN })).toEqual({});
  expect(read({ 'market:a': { ...RUN, day: 'yesterday' } })).toEqual({});
  expect(read({ 'market:a': { ...RUN, values: [1, 2] } })).toEqual({});
  expect(read({ 'market:a': { ...RUN, values: [1, 2, 3, 'four'] } })).toEqual({});
  expect(read({ 'market:a': { ...RUN, rate: 0 } })).toEqual({});
  expect(read({ 'home:a': { ...RUN, rate: null } })).toEqual({ 'home:a': { ...RUN, rate: null } });
  expect(sanitizeBaselines(null)).toEqual({});
});
