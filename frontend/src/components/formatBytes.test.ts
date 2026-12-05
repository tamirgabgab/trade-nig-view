import { formatBytes } from './formatBytes.ts';

describe('formatBytes', () => {
  it('never rounds a size that is there down to nothing', () => {
    expect(formatBytes(1_200_000_000)).toBe('1.20 GB');
    expect(formatBytes(98_000_000)).toBe('98 MB');
    expect(formatBytes(499_200)).toBe('0.50 MB'); // twenty sessions of order flow
    expect(formatBytes(24_960)).toBe('25 kB'); // one session: not "0.0 MB"
    expect(formatBytes(300)).toBe('1 kB');
    expect(formatBytes(0)).toBe('0 MB');
  });
});
