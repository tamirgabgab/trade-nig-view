import { readFile } from 'node:fs/promises';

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

/** The Ticker tape's frame on one chart (its canvas as a data URL): running or still. */
export function tapeFrame(chart: Locator): Promise<string | null> {
  return chart
    .getByTestId('chart-canvas')
    .evaluate(
      (host) =>
        host.querySelector<HTMLCanvasElement>('canvas[data-animated="ticker"]')?.toDataURL() ??
        null,
    );
}

/** Asked until the chart has settled: its grid may have just changed. */
export async function expectTapeInBand(chart: Locator): Promise<void> {
  await expect(async () => {
    const { plot, tape, bandInk } = await geometry(chart, BAND);
    if (tape === null) throw new Error('no tape');
    expect(tape.right).toBeLessThanOrEqual(plot.right + 1); // never under the price scale
    expect(tape.top).toBeGreaterThanOrEqual(plot.height - BAND - 1); // under the volume
    expect(tape.bottom).toBeLessThanOrEqual(plot.height + 1); // above the time scale
    expect(bandInk).toBeLessThan(0.1); // no volume bars in the band
  }).toPass({ timeout: 10_000 });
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

/** The camera menu's PNG, with the chart's background under it or not (ER5). */
async function cameraPng(page: Page, withBackground: boolean): Promise<string> {
  const camera = page.getByRole('button', { name: 'Take a snapshot' });
  await camera.click();
  const option = page.getByRole('menuitemcheckbox', { name: 'With the background' });
  if ((await option.getAttribute('aria-checked')) !== String(withBackground)) await option.click();
  const download = page.waitForEvent('download');
  await page.getByRole('menuitem', { name: 'Download PNG' }).click();
  return (await readFile(await (await download).path())).toString('base64');
}

/**
 * A snapshot with its background against the background on screen (ER5, ADR 0235), where the
 * chart draws nothing (the PNG without the background shows the theme's colour there): the share
 * of those pixels within 8 levels of the background alone on screen (the chart and its overlays
 * hidden), and the same share on the background's marks only (more than 8 levels from its
 * commonest colour, e.g. the dots), which a shift of a few pixels fails. Needs a still background.
 */
export async function snapshotOverBackground(
  page: Page,
): Promise<{ same: number; marks: number; markPixels: number }> {
  const plain = await cameraPng(page, false);
  const under = await cameraPng(page, true);
  const area = page.getByTestId('chart-canvas');
  const box = await area.boundingBox();
  if (box === null) throw new Error('no chart');
  // Everything in the chart's box hidden but its background (a hidden parent's child may show).
  await page.evaluate(() => {
    document.body.style.visibility = 'hidden';
    const layer = document.querySelector<HTMLElement>('[data-testid="chart-backdrop"]');
    if (layer !== null) layer.style.visibility = 'visible';
  });
  const shot = (await page.screenshot({ clip: box })).toString('base64');
  await page.evaluate(() => {
    document.body.style.visibility = '';
    const layer = document.querySelector<HTMLElement>('[data-testid="chart-backdrop"]');
    if (layer !== null) layer.style.visibility = '';
  });
  return page.evaluate(
    async ({ plain, under, shot }) => {
      const pixels = async (png: string) => {
        // Not `fetch` of a data: address: the page may only speak to its server (DH1).
        const bytes = Uint8Array.from(atob(png), (c) => c.charCodeAt(0));
        const bitmap = await createImageBitmap(new Blob([bytes], { type: 'image/png' }));
        const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
        const context = canvas.getContext('2d');
        if (context === null) throw new Error('no 2d context');
        context.drawImage(bitmap, 0, 0);
        return context.getImageData(0, 0, bitmap.width, bitmap.height);
      };
      const [a, b, s] = await Promise.all([pixels(plain), pixels(under), pixels(shot)]);
      const band = a.height - s.height; // the title band on top of both PNGs
      const rgb = (image: ImageData, x: number, y: number): number[] => {
        const i = (y * image.width + x) * 4;
        return [...image.data.subarray(i, i + 3)];
      };
      const key = ([r = 0, g = 0, b = 0]: number[]) => (r << 16) | (g << 8) | b;
      const near = (p: number[], q: number[]) => p.every((v, c) => Math.abs(v - (q[c] ?? 0)) <= 8);
      /** The commonest colour of `image` from row `top` (every third pixel). */
      const commonest = (image: ImageData, top: number): number[] => {
        const counts = new Map<number, [number, number[]]>();
        for (let y = top; y < image.height; y += 3) {
          for (let x = 0; x < image.width; x += 3) {
            const colour = rgb(image, x, y);
            const seen = counts.get(key(colour));
            counts.set(key(colour), [(seen?.[0] ?? 0) + 1, colour]);
          }
        }
        return [...counts.values()].sort((p, q) => q[0] - p[0])[0]?.[1] ?? [];
      };
      const theme = key(commonest(a, band));
      const base = commonest(s, 0);
      let blank = 0;
      let same = 0;
      let marks = 0;
      let marked = 0;
      for (let y = 0; y < s.height; y++) {
        for (let x = 0; x < Math.min(a.width, s.width); x++) {
          if (key(rgb(a, x, y + band)) !== theme) continue;
          blank++;
          const screen = rgb(s, x, y);
          const match = near(rgb(b, x, y + band), screen);
          if (match) same++;
          if (!near(screen, base)) {
            marks++;
            if (match) marked++;
          }
        }
      }
      return { same: same / blank, marks: marked / marks, markPixels: marks };
    },
    { plain, under, shot },
  );
}

/**
 * How many opaque pixels of the price pane's series canvas are each colour (within 8 a channel):
 * the candles' own colours (ER6's Terminal mode). The volume is translucent, so it never counts.
 */
export function chartInk(page: Page, colours: readonly string[]): Promise<number[]> {
  return page
    .getByTestId('chart-canvas')
    .first()
    .evaluate((host, hexes) => {
      const cells = [...host.querySelectorAll('table tr:first-child > td')];
      const pane = cells.reduce((a, b) =>
        b.getBoundingClientRect().width > a.getBoundingClientRect().width ? b : a,
      );
      const ctx = pane.querySelector('canvas')?.getContext('2d') ?? null;
      if (ctx === null || ctx.canvas.width === 0) return hexes.map(() => 0);
      const { data } = ctx.getImageData(0, 0, ctx.canvas.width, ctx.canvas.height);
      const targets = hexes.map((hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)));
      const counts = hexes.map(() => 0);
      for (let p = 0; p < data.length; p += 4) {
        if ((data[p + 3] ?? 0) < 250) continue;
        targets.forEach((rgb, k) => {
          if (rgb.every((v, j) => Math.abs(v - (data[p + j] ?? 0)) <= 8))
            counts[k] = (counts[k] ?? 0) + 1;
        });
      }
      return counts;
    }, colours);
}
