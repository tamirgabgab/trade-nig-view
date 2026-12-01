import { describe, expect, it } from 'vitest';

import { useNewsStore } from './newsStore.ts';

describe('newsStore', () => {
  it('remembers the marks switch, never the picked bar, and reads only a true as on', async () => {
    useNewsStore.getState().setMarks(true);
    useNewsStore.getState().setPick({ symbol: 'AAPL', interval: '1D', time: '2026-11-19' });
    expect(JSON.parse(localStorage.getItem('chartlab.news') ?? '{}')).toEqual({
      state: { marks: true },
      version: 1,
    });
    localStorage.setItem('chartlab.news', JSON.stringify({ state: { marks: 'yes' }, version: 1 }));
    await useNewsStore.persist.rehydrate();
    expect(useNewsStore.getState().marks).toBe(false);
  });
});
