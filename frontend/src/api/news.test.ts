import { describe, expect, it } from 'vitest';

import { hasNews, parseNews, parseNewsStudy } from './news.ts';

const HEADLINE = {
  id: 7,
  time: 1_763_665_200,
  headline: 'Apple beats',
  source: 'benzinga',
  url: 'https://www.benzinga.com/x',
  tags: ['earnings'],
  day: '2026-11-20',
};

describe('parseNews', () => {
  it('reads the bars newest first, the later group and the unusual marks', () => {
    const news = parseNews({
      symbol: 'AAPL',
      interval: '1D',
      offered: true,
      since: '2015-01-02',
      bars: [
        { time: null, count: 1, ratio: null, unusual: false, headlines: [HEADLINE] },
        { time: '2026-11-20', count: null, ratio: null, unusual: false, headlines: [] },
      ],
      unusual: [
        { time: '2026-11-19', count: 9 },
        { time: null, count: 3 },
      ],
    });
    expect(news.offered).toBe(true);
    expect(news.since).toBe('2015-01-02');
    expect(news.bars[0]).toEqual({
      time: null,
      count: 1,
      ratio: null,
      unusual: false,
      headlines: [HEADLINE],
    });
    expect(news.bars[1]?.count).toBeNull(); // not all downloaded
    expect(news.unusual).toEqual([{ time: '2026-11-19', count: 9 }]); // a mark needs its bar
  });

  it('keeps only http(s) links: an outside source never puts a script in an href', () => {
    const bar = (url: string) => ({
      time: '2026-11-20',
      count: 1,
      ratio: 1,
      unusual: false,
      headlines: [{ ...HEADLINE, url }],
    });
    const urls = ['javascript:alert(1)', 'HTTP://a.b/c', 'data:text/html,x'].map(
      (url) => parseNews({ bars: [bar(url)] }).bars[0]?.headlines[0]?.url,
    );
    expect(urls).toEqual(['', 'HTTP://a.b/c', '']);
  });

  it('reads DT8: tags, day, the moves by day and the time seen; an E9 body reads none', () => {
    const news = parseNews({
      bars: [{ time: null, count: 1, ratio: null, unusual: false, headlines: [HEADLINE] }],
      moves: [
        { day: '2026-11-20', move: 3.5, state: 'closed', age_s: null },
        { day: '2026-11-23', move: null, state: 'odd', age_s: null },
      ],
      seen: 1_763_000_000,
    });
    expect(news.bars[0]?.headlines[0]?.tags).toEqual(['earnings']);
    expect(news.moves['2026-11-20']).toEqual({
      day: '2026-11-20',
      move: 3.5,
      state: 'closed',
      age_s: null,
    });
    expect(news.seen).toBe(1_763_000_000);
    const e9 = parseNews({ bars: [{ time: null, headlines: [{ ...HEADLINE, tags: undefined }] }] });
    expect(e9.bars[0]?.headlines[0]?.tags).toEqual([]);
    expect(e9.moves).toEqual({});
    expect(e9.seen).toBeNull();
  });

  it('rejects a body that is not an object', () => {
    expect(() => parseNews(null)).toThrow('Unexpected /api/news response');
  });
});

describe('parseNewsStudy', () => {
  it('reads the bands, with null where the backend has no value', () => {
    const study = parseNewsStudy({
      symbol: 'AAPL',
      benchmark: 'SPY',
      offsets: [-1, 0, 1],
      unusual_days: 4,
      events: ['2025-06-02', '2026-03-02'],
      signed: { mean: [0, 0.01, -0.002], lo: [null, -0.01, -0.02], hi: [null, 0.03, 0.016] },
      absolute: { mean: [0.01, 0.03, 0.02], lo: [0, 0.02, 0.015], hi: [0.02, 0.04, 0.025] },
      other_signed: 0.0004,
      other_absolute: 0.012,
    });
    expect(study.benchmark).toBe('SPY');
    expect(study.unusualDays).toBe(4);
    expect(study.signed.lo).toEqual([null, -0.01, -0.02]);
    expect(study.absolute.mean[2]).toBe(0.02);
    expect(study.otherAbsolute).toBe(0.012);
    expect(parseNewsStudy({ benchmark: null }).benchmark).toBeNull(); // SPY itself
  });
});

describe('hasNews', () => {
  it('is for US stocks and ETFs only', () => {
    const ny = 'America/New_York';
    expect(hasNews({ type: 'stock', timezone: ny })).toBe(true);
    expect(hasNews({ type: 'etf', timezone: ny })).toBe(true);
    expect(hasNews({ type: 'stock', timezone: 'Asia/Jerusalem' })).toBe(false);
    expect(hasNews({ type: 'index', timezone: ny })).toBe(false);
  });
});
