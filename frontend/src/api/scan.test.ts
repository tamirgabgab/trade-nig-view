import { nextScanMs, parseScan, type ScanResult } from './scan.ts';

const at = (as_of: number, window_end: number) =>
  ({ as_of, window_end, session_open: 0, rows: [], left_out: [] }) as unknown as ScanResult;

describe('the scan', () => {
  it('refreshes at the next 5m close (and 5 s) until the window ends', () => {
    expect(nextScanMs(undefined, 0)).toBe(false);
    expect(nextScanMs(at(1_000, 900), 1_000_000)).toBe(false);
    expect(nextScanMs(at(1_000, 9_000), 1_000_000)).toBe((300 - 100) * 1000 + 5000);
    expect(nextScanMs(at(1_200, 9_000), 1_200_000)).toBe(305_000);
  });

  it('scans once more while a row waits for the window’s late last bar (DT17)', () => {
    const waiting = {
      ...at(1_000, 900),
      rows: [{ state: 'waiting' }],
    } as unknown as ScanResult;
    expect(nextScanMs(waiting, 1_000_000)).toBe((300 - 100) * 1000 + 5000);
  });

  it('rejects a body that is not a scan', () => {
    expect(() => parseScan({ rows: [] })).toThrow('Unexpected /api/scan/orb response');
    expect(parseScan({ rows: [], left_out: [] }).rows).toEqual([]);
  });
});
