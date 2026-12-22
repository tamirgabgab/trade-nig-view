import { expect, type Locator, type Page } from '@playwright/test';

/**
 * The chart backgrounds read from the pixels: the Ticker's band (ER1, ADR 0223), the tape's drawn
 * box, the plot's edge and the chart's own ink in the band; and the Regime tint (ER2, ADR 0224).
 * Shared by backdrops.spec, backdrop-gallery.spec and demo-er.spec.
 */

export const BAND = 22; // AnimatedBackdrop's TAPE_BAND

/** Saves `backdrop` (and `motion`) as the chart background, then reloads. */
export async function backdrop(
  page: Page,
  backdrop: string,
  motion: 'full' | 'reduced' = 'full',
): Promise<void> {
  const doc = (await (await page.request.get('/api/settings')).json()) as {
    revision: number;
    settings: { appearance: Record<string, unknown> };
  };
  doc.settings.appearance = { ...doc.settings.appearance, backdrop, motion };
  const saved = await page.request.put('/api/settings', {
    data: { revision: doc.revision, settings: doc.settings },
  });
  expect(saved.ok()).toBe(true);
  await page.reload();
}

export const ticker = (page: Page, motion: 'full' | 'reduced' = 'full'): Promise<void> =>
  backdrop(page, 'ticker', motion);

/**
 * The tint along the top of the price pane: the longest run of tinted columns (CSS px) and the
 * alpha (0 to 255) most of it has (a grid line across it is opaque). A pixel counts only if
 * tinted on three rows, so a horizontal grid line on one of them does not.
 */
export function topTint(chart: Locator): Promise<{ run: number; alpha: number }> {
  return chart.getByTestId('chart-canvas').evaluate((host) => {
    const cells = [...host.querySelectorAll('table tr:first-child > td')];
    const pane = cells.reduce((a, b) =>
      b.getBoundingClientRect().width > a.getBoundingClientRect().width ? b : a,
    );
    const ctx = pane.querySelector('canvas')?.getContext('2d') ?? null;
    if (ctx === null || ctx.canvas.width === 0) return { run: 0, alpha: 0 };
    const { width } = ctx.canvas;
    const scale = width / ctx.canvas.getBoundingClientRect().width;
    const rows = [2, 6, 10].map((y) => ctx.getImageData(0, Math.round(y * scale), width, 1).data);
    const alphas = Array.from({ length: width }, (_, x) =>
      Math.min(...rows.map((row) => row[x * 4 + 3] ?? 0)),
    );
    let best = { start: 0, end: 0 };
    let start = 0;
    alphas.forEach((a, x) => {
      if (a === 0) start = x + 1;
      else if (x + 1 - start > best.end - best.start) best = { start, end: x + 1 };
    });
    const counts = new Map<number, number>();
    for (const a of alphas.slice(best.start, best.end)) counts.set(a, (counts.get(a) ?? 0) + 1);
    const alpha = [...counts].reduce((a, b) => (b[1] > a[1] ? b : a), [0, 0])[0];
    return { run: (best.end - best.start) / scale, alpha };
  });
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

/** The E2E bars of AAPL trend from June to August 2023 (the Regime indicator's +1 there). */
export async function toTrend(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Go to date' }).click();
  const calendar = page.getByRole('dialog', { name: 'Go to date' });
  await calendar.getByRole('combobox', { name: 'Year' }).selectOption('2023');
  await calendar.getByRole('combobox', { name: 'Month' }).selectOption('Jul');
  await calendar.getByRole('button', { name: '17/07/2023' }).click();
  await page.mouse.move(0, 0);
}
