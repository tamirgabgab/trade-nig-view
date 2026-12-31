import { REFINANCED, REFINANCE_HISTORY } from '../../test/mortgageBody.ts';
import { exampleMortgage } from '../../store/mortgageStore.ts';
import { byMove, historySentence, ratesOf, refinanceStory, sweepAt } from './refinanceWords.ts';

const [FIXED, PRIME] = REFINANCED.tracks;

describe('refinanceStory', () => {
  it('says what is gained, the payment, when what was paid is back, and which tracks gain', () => {
    expect(refinanceStory(REFINANCED)).toBe(
      'Refinancing gains ₪18,000.00 after ₪19,013.00 of fees, in the value of 31/12/2026. The ' +
        'next payment falls by ₪222.00, and what is paid on the day is back after 98 months. ' +
        'Track 1 gains by itself; track 2 does not.',
    );
  });

  it('says a loss, the other costs and a payment that rises; nothing apart when all are alike', () => {
    const lost = {
      ...REFINANCED,
      gain: -500,
      costs: 3000,
      payment: [2000, 2100],
      back_months: null,
      tracks: REFINANCED.tracks.slice(1),
    } satisfies typeof REFINANCED;
    expect(refinanceStory(lost)).toBe(
      'Refinancing loses ₪500.00 after ₪19,013.00 of fees and ₪3,000.00 of other costs, in the ' +
        'value of 31/12/2026. The next payment rises by ₪100.00, and what is paid on the day ' +
        'never comes back.',
    );
    // Nothing is paid on the day (the fee is in the loan): nothing has to come back, at a loss too.
    expect(refinanceStory({ ...lost, cash: 0, payment: [2000, 2000] })).toMatch(
      /The next payment stays the same\.$/,
    );
  });
});

it('quotes prime as its spread, of the old loan and of the new one', () => {
  const form = exampleMortgage();
  if (FIXED === undefined || PRIME === undefined) throw new Error('two tracks');
  expect(ratesOf(FIXED, form)).toEqual({
    now: '4.80%',
    offer: '3.50%',
    decides: '4.16%',
    prime: false,
  });
  expect(ratesOf(PRIME, form)).toMatchObject({
    now: 'Prime −0.50%',
    offer: 'Prime −0.45%',
    decides: 'Prime −0.50%',
  });
  // Prime replaced by a fixed rate: each is quoted as its own kind.
  const [a, b, c] = form.tracks;
  if (!a || !b || !c) throw new Error('three tracks');
  const other = { ...form, tracks: [a, { ...b, to: { ...b.to, type: 'fixed' as const } }, c] };
  expect(ratesOf({ ...PRIME, offer_pct: 4.1, pays_below_pct: null }, other)).toEqual({
    now: 'Prime −0.50%',
    offer: '4.10%',
    decides: 'No rate',
    prime: false,
  });
});

it('opens history at the years nearest the loan’s, and parts the starts by the average rate', () => {
  expect(sweepAt(REFINANCE_HISTORY, null).years).toBe(5);
  expect(sweepAt(REFINANCE_HISTORY, 1).years).toBe(1);
  const groups = byMove(sweepAt(REFINANCE_HISTORY, null).starts);
  expect(groups.map((g) => [g.name, g.starts.length])).toEqual([
    ['All the starts', 3],
    ['The average rate fell since', 2],
    ['It rose, or stayed', 1],
  ]);
  expect(historySentence(REFINANCE_HISTORY)).toBe(
    'Of 3 loans refinanced after 5 years, 66.67% gained; half of them gained less than ₪3,000.00.',
  );
  const [sweep] = REFINANCE_HISTORY.sweeps.filter((s) => s.years === 5);
  if (sweep === undefined) throw new Error('a sweep of five years');
  const lost = { ...sweep, starts: sweep.starts.map((s) => ({ ...s, gain: -633 })) };
  expect(historySentence({ ...REFINANCE_HISTORY, sweeps: [lost] })).toMatch(
    /0\.00% gained; half of them lost more than ₪633\.00\.$/,
  );
});
