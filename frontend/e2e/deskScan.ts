import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

// DT14 (ADR 0135). The e2e backend is offline and its bars end before today, so the scan has no
// row with a bar: the test answers /api/scan/orb itself with a row read from the 5m fixture's
// last session. Everything after it (the exit rules, the History Run, the size, the check, the
// alerts and the journal) is the real backend.
const RANGE_BARS = 3; // 15 minutes of 5m bars
const ENTRY_BAR = 20;

interface Bar {
  time: number;
  high: number;
  low: number;
  close: number;
}

function lastSession(): Bar[] {
  const file = join(dirname(fileURLToPath(import.meta.url)), 'data', '5m', 'AAPL.csv');
  const rows = readFileSync(file, 'utf8').trim().split(/\r?\n/).slice(1);
  const day = (rows.at(-1) ?? '').slice(0, 10);
  return rows
    .filter((r) => r.startsWith(day))
    .map((r) => {
      const [time = '', , high, low, close] = r.split(',');
      return {
        time: Date.parse(time) / 1000,
        high: Number(high),
        low: Number(low),
        close: Number(close),
      };
    });
}

/** The scan's answer: AAPL matched the rule at the session's 21st bar, on the side its close is
 *  of the opening range's mid (so the range rule's stop is on the losing side). */
export function scanOf(session: Bar[] = lastSession()) {
  const range = session.slice(0, RANGE_BARS);
  const high = Math.max(...range.map((b) => b.high));
  const low = Math.min(...range.map((b) => b.low));
  const bar = session[ENTRY_BAR];
  const first = session[0];
  if (bar === undefined || first === undefined) throw new Error('the 5m fixture is too short');
  const side = bar.close > (high + low) / 2 ? 'long' : 'short';
  return {
    side,
    bar,
    body: {
      as_of: bar.time + 310,
      session_open: first.time,
      window_end: first.time + 6 * 3600,
      rows: [
        {
          symbol: 'AAPL',
          display: 'AAPL',
          side,
          state: 'triggered',
          candidate: true,
          level: side === 'long' ? high : low,
          last: bar.close,
          last_time: bar.time,
          age_s: 10,
          distance_pct: 0,
          trigger_time: bar.time,
          trigger_price: bar.close,
          volume_low: false,
          relative_volume: 1.5,
          dollar_volume: 1_000_000,
          note: null,
        },
      ],
      left_out: [],
      candidates: 1,
      no_data: 0,
      survivorship: 'Today’s listed symbols only.',
    },
  };
}
