/** GET /api/news/study and /api/news bodies for AAPL (E9), as the backend sends them. */
const OFFSETS = Array.from({ length: 16 }, (_, i) => i - 5);
const at = (next: number, rest: number) => OFFSETS.map((k) => (k === 1 ? next : rest));

export const NEWS_STUDY_BODY = {
  symbol: 'AAPL',
  benchmark: 'SPY',
  offsets: OFFSETS,
  unusual_days: 14,
  events: Array.from({ length: 12 }, (_, i) => `2025-0${String((i % 9) + 1)}-02`),
  signed: { mean: at(0.001, 0), lo: at(-0.003, -0.002), hi: at(0.005, 0.002) },
  absolute: { mean: at(0.021, 0.013), lo: at(0.016, 0.01), hi: at(0.026, 0.016) },
  other_signed: 0.0002,
  other_absolute: 0.013,
};

const headline = (id: number, time: number, text: string) => ({
  id,
  time,
  headline: text,
  source: 'benzinga',
  url: `https://www.benzinga.com/${String(id)}`,
});

export const NEWS_BODY = {
  symbol: 'AAPL',
  interval: '1D',
  offered: true,
  since: '2015-01-02',
  bars: [
    {
      time: null,
      count: 1,
      ratio: null,
      unusual: false,
      headlines: [headline(3, 1_763_690_000, 'After hours')],
    },
    {
      time: '2026-11-19',
      count: 2,
      ratio: 4.5,
      unusual: true,
      headlines: [
        headline(2, 1_763_580_000, 'Apple guides up'),
        headline(1, 1_763_570_000, 'Apple beats'),
      ],
    },
  ],
  unusual: [{ time: '2026-11-19', count: 2 }],
};
