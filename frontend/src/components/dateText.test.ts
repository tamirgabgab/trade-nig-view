import { daysBetween, maskDay, parseDay } from './dateText.ts';

describe('parseDay', () => {
  it('reads DD/MM/YYYY, its short forms, other separators, eight digits and ISO', () => {
    expect(parseDay('05/01/2021')).toBe('2021-01-05');
    expect(parseDay(' 5/1/2021 ')).toBe('2021-01-05');
    expect(parseDay('05.01.2021')).toBe('2021-01-05');
    expect(parseDay('05-01-2021')).toBe('2021-01-05');
    expect(parseDay('05012021')).toBe('2021-01-05');
    expect(parseDay('2021-01-05')).toBe('2021-01-05');
  });

  it('refuses what is not a real date', () => {
    expect(parseDay('31/02/2021')).toBeNull();
    expect(parseDay('29/02/2021')).toBeNull();
    expect(parseDay('29/02/2024')).toBe('2024-02-29');
    expect(parseDay('00/01/2021')).toBeNull();
    expect(parseDay('01/13/2021')).toBeNull();
    expect(parseDay('1/1/21')).toBeNull();
    expect(parseDay('')).toBeNull();
    expect(parseDay('abc')).toBeNull();
  });

  it('keeps a year under 100 as it is', () => {
    expect(parseDay('01/01/0050')).toBe('0050-01-01');
  });
});

describe('maskDay', () => {
  it('adds a slash after the day and the month, once', () => {
    expect(maskDay('05', '0')).toBe('05/');
    expect(maskDay('05/01', '05/0')).toBe('05/01/');
    expect(maskDay('05/01/2', '05/01/')).toBe('05/01/2');
  });

  it('drops a slash typed after the one it added', () => {
    expect(maskDay('12//', '12/')).toBe('12/');
    expect(maskDay('12/05/.', '12/05/')).toBe('12/05/');
    expect(maskDay('1/', '1')).toBe('1/');
  });

  it('splits eight pasted digits and leaves a deletion alone', () => {
    expect(maskDay('05012021', '')).toBe('05/01/2021');
    expect(maskDay('05/', '05/0')).toBe('05/');
    expect(maskDay('0', '05')).toBe('0');
  });
});

describe('daysBetween', () => {
  it('lists every day, inclusive, or the weekdays only', () => {
    expect(daysBetween('2024-02-28', '2024-03-01')).toEqual([
      '2024-02-28',
      '2024-02-29',
      '2024-03-01',
    ]);
    // Fri 01/03/2024 to Mon 04/03/2024.
    expect(daysBetween('2024-03-01', '2024-03-04', true)).toEqual(['2024-03-01', '2024-03-04']);
    expect(daysBetween('2024-03-02', '2024-03-01')).toEqual([]);
  });
});
