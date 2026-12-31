import { HISTORY } from '../../test/mortgageBody.ts';
import { byRate, disagree, historyFile, spreadOf } from './mortgageHistory.ts';
import { firstToRepay } from './mortgageWords.ts';

const ten = HISTORY.sweeps[1]?.windows ?? [];

describe('mortgageHistory', () => {
  it('cuts the starts in three by the rate on their day', () => {
    const groups = byRate(ten);
    expect(groups.map((g) => g.windows.length)).toEqual([9, 3, 3, 3]);
    expect(groups[1]?.windows.every((w) => w.rate_pct <= 3.7)).toBe(true);
    // A rate that never moved: no thirds to tell apart.
    const flat = byRate(ten.map((w) => ({ ...w, rate_pct: 0.1 })));
    expect(flat.map((g) => g.windows.length)).toEqual([9]);
  });

  it('counts the starts whose two measures disagree', () => {
    // A shorter loan: ahead from the fourth start on, the return above its 4.5% from the fifth.
    expect(disagree(ten, 'shorter')).toBe(1);
    // Lower payments: ahead in the last start alone, the return above its 5.5% from the sixth.
    expect(disagree(ten, 'lower')).toBe(3);
  });

  it('counts a start with nothing ahead as not ahead', () => {
    expect(spreadOf([])).toBeNull();
    expect(spreadOf([-1, 0, 1, 2])?.ahead).toBe(0.5);
  });

  it('names every track within what the screen shows', () => {
    expect(firstToRepay([5.571, 4, 5.569])).toEqual([0, 2]);
    expect(firstToRepay([null, 3])).toEqual([1]);
    expect(firstToRepay([null, null])).toEqual([]);
  });

  it('has a row for every start of every length in the file', () => {
    expect(historyFile(HISTORY)).toHaveLength(15);
    expect(historyFile(HISTORY)[0]).toMatchObject({ months: 60, start: '2003-01-31' });
  });
});
