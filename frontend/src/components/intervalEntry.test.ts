import { describe, expect, it } from 'vitest';

import type { SymbolInfo } from '../api/market.ts';
import { opensInterval, parseInterval, readInterval } from './intervalEntry.ts';

const info = (patch: Partial<SymbolInfo>) => ({ type: 'stock', ...patch }) as SymbolInfo;

describe('parseInterval', () => {
  it.each([
    ['15', '15m'],
    ['15m', '15m'],
    ['90', '90m'],
    ['60', '1h'],
    ['240', '4h'],
    ['4h', '4h'],
    ['4H', '4h'],
    ['30s', '30s'],
    ['h', '1h'],
    ['D', '1D'],
    ['d', '1D'],
    [' 1w ', '1W'],
    ['M', '1M'],
    ['1', '1m'],
    ['1M', '1M'],
    ['1m', '1m'],
  ])('reads %j as %s', (text, interval) => {
    expect(parseInterval(text)).toBe(interval);
  });

  it.each(['', '0', '7', '2D', '120', '15x', 'D1', '-5', '1.5h'])('refuses %j', (text) => {
    expect(parseInterval(text)).toBeNull();
  });
});

describe('readInterval', () => {
  it('says which interval does not exist, and which this symbol has no bars of', () => {
    expect(readInterval('7', info({}))).toEqual({ error: 'There is no “7” interval.' });
    expect(readInterval('5s', info({ hasSeconds: false }))).toHaveProperty('error');
    expect(readInterval('5s', info({ hasSeconds: true }))).toEqual({ interval: '5s' });
    expect(readInterval('15', info({ type: 'synthetic' }))).toHaveProperty('error');
    expect(readInterval('1h', info({ type: 'synthetic' }))).toEqual({ interval: '1h' });
  });
});

it('a comma opens the field, on a Hebrew layout too, and not inside a field', () => {
  const press = (init: KeyboardEventInit) => new KeyboardEvent('keydown', init);
  expect(opensInterval(press({ key: ',', code: 'Comma' }))).toBe(true);
  expect(opensInterval(press({ key: 'ת', code: 'Comma' }))).toBe(true);
  expect(opensInterval(press({ key: '<', code: 'Comma', shiftKey: true }))).toBe(false);
  expect(opensInterval(press({ key: ',', code: 'Comma', ctrlKey: true }))).toBe(false);
  const field = document.createElement('input');
  let opened: boolean | undefined;
  field.addEventListener('keydown', (event) => {
    opened = opensInterval(event);
  });
  field.dispatchEvent(press({ key: ',', code: 'Comma' }));
  expect(opened).toBe(false);
});
