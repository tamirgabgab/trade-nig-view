import { QUANT_DEFAULTS, sanitizeQuant } from './quantSettings.ts';

describe('sanitizeQuant (QB1)', () => {
  it('keeps a valid document and fills what is missing', () => {
    const q = { window: 90, min_half_life: 3, max_half_life: 40, entry: 1.5 };
    expect(sanitizeQuant(q)).toEqual(q);
    expect(sanitizeQuant(undefined)).toEqual(QUANT_DEFAULTS);
    expect(sanitizeQuant({ window: 90 })).toEqual({ ...QUANT_DEFAULTS, window: 90 });
  });

  it('drops a value out of range and resets a reversed band', () => {
    expect(sanitizeQuant({ window: 19 }).window).toBe(60);
    expect(sanitizeQuant({ window: 60.5 }).window).toBe(60);
    expect(sanitizeQuant({ entry: 0 }).entry).toBe(1.25);
    expect(sanitizeQuant({ min_half_life: 40, max_half_life: 10 })).toEqual(QUANT_DEFAULTS);
  });
});
