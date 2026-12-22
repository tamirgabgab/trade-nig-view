import { expect, type Locator, type Page } from '@playwright/test';

/**
 * The Ticker background's band (ER1, ADR 0223), read from the pixels: the tape's drawn box, the
 * plot's edge and the chart's own ink in the band. Shared by backdrops.spec and demo-er.spec.
 */

export const BAND = 22; // AnimatedBackdrop's TAPE_BAND

export async function ticker(page: Page, motion: 'full' | 'reduced' = 'full'): Promise<void> {
  const doc = (await (await page.request.get('/api/settings')).json()) as {
    revision: number;
    settings: { appearance: Record<string, unknown> };
  };
  doc.settings.appearance = { ...doc.settings.appearance, backdrop: 'ticker', motion };
  const saved = await page.request.put('/api/settings', {
    data: { revision: doc.revision, settings: doc.settings },
  });
  expect(saved.ok()).toBe(true);
  await page.reload();
}

interface Geometry {
  /** The plot's right edge (where the price scale starts) and the price pane's height. */
  plot: { right: number; height: number };
  /** The tape's drawn pixels, in CSS px from the chart's top left; null when none. */
  tape: { left: number; right: number; top: number; bottom: number } | null;
  /** The share of the band's rows the chart itself paints on (volume bars would fill them). */
  bandInk: number;
}

/** Reads one chart's plot, its tape's pixels and the chart's own ink in the band. */
export function geometry(chart: Locator, band: number): Promise<Geometry> {
  return chart.getByTestId('chart-canvas').evaluate((host, band) => {
    const origin = host.getBoundingClientRect();
    // The price pane: the widest cell of the chart's first row (its scales are beside it).
    const cells = [...host.querySelectorAll('table tr:first-child > td')];
    const pane = cells.reduce((a, b) =>
      b.getBoundingClientRect().width > a.getBoundingClientRect().width ? b : a,
    );
    const box = pane.getBoundingClientRect();
    const plot = { right: box.right - origin.left, height: box.height };

    const ink = (canvas: HTMLCanvasElement, rows: [number, number] | null) => {
      const ctx = canvas.getContext('2d');
      if (ctx === null || canvas.width === 0) return null;
      const scale = canvas.width / canvas.getBoundingClientRect().width;
      const { data, width, height } = ctx.getImageData(0, 0, canvas.width, canvas.height);
      const from = rows === null ? 0 : Math.floor(rows[0] * scale);
      const to = rows === null ? height : Math.min(height, Math.ceil(rows[1] * scale));
      let left = Infinity;
      let right = -1;
      let top = Infinity;
      let bottom = -1;
      let count = 0;
      for (let y = from; y < to; y += 1) {
        for (let x = 0; x < width; x += 1) {
          if ((data[(y * width + x) * 4 + 3] ?? 0) === 0) continue;
          count += 1;
          left = Math.min(left, x);
          right = Math.max(right, x);
          top = Math.min(top, y);
          bottom = Math.max(bottom, y);
        }
      }
      if (count === 0) return { count, box: null };
      const at = canvas.getBoundingClientRect();
      return {
        count: count / (width * Math.max(1, to - from)),
        box: {
          left: at.left - origin.left + left / scale,
          right: at.left - origin.left + (right + 1) / scale,
          top: at.top - origin.top + top / scale,
          bottom: at.top - origin.top + (bottom + 1) / scale,
        },
      };
    };

    const tapeCanvas = host.querySelector<HTMLCanvasElement>('canvas[data-animated="ticker"]');
    const tape = tapeCanvas === null ? null : (ink(tapeCanvas, null)?.box ?? null);
    // The chart's own drawing in the band's inner rows (the pane's first canvas).
    const chartCanvas = pane.querySelector('canvas');
    const bandRows: [number, number] = [plot.height - band + 4, plot.height - 4];
    const bandInk = chartCanvas === null ? 0 : (ink(chartCanvas, bandRows)?.count ?? 0);
    return { plot, tape, bandInk };
  }, band);
}

export async function expectTapeInBand(chart: Locator): Promise<void> {
  await expect
    .poll(async () => (await geometry(chart, BAND)).tape !== null, { timeout: 10_000 })
    .toBe(true);
  const { plot, tape, bandInk } = await geometry(chart, BAND);
  if (tape === null) throw new Error('no tape');
  expect(tape.right).toBeLessThanOrEqual(plot.right + 1); // never under the price scale
  expect(tape.top).toBeGreaterThanOrEqual(plot.height - BAND - 1); // under the volume
  expect(tape.bottom).toBeLessThanOrEqual(plot.height + 1); // above the time scale
  expect(bandInk).toBeLessThan(0.1); // no volume bars in the band
}
