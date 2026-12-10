import { describe, expect, it } from 'vitest';

import { takeOldMarks } from './newsStore.ts';

describe('newsStore', () => {
  it('reads the marks switch kept before DEF8 once, and only a true as on', () => {
    localStorage.setItem('chartlab.news', JSON.stringify({ state: { marks: true }, version: 1 }));
    expect(takeOldMarks()).toBe(true);
    expect(localStorage.getItem('chartlab.news')).toBeNull();
    expect(takeOldMarks()).toBe(false);
    localStorage.setItem('chartlab.news', JSON.stringify({ state: { marks: 'yes' }, version: 1 }));
    expect(takeOldMarks()).toBe(false);
    localStorage.setItem('chartlab.news', '{not json');
    expect(takeOldMarks()).toBe(false);
  });
});
