import { downloadImage } from '../snapshot.ts';

/** The computed properties an SVG needs to look the same without the page's style sheets. */
const PAINT = [
  'fill',
  'fill-opacity',
  'stroke',
  'stroke-width',
  'stroke-dasharray',
  'stroke-opacity',
  'stroke-linecap',
  'stroke-linejoin',
  'paint-order',
  'opacity',
  'font-family',
  'font-size',
  'font-weight',
  'text-anchor',
  'dominant-baseline',
  'visibility',
  'display',
] as const;

const TITLE_PX = 14;
const LEGEND_PX = 12;
const PAD = 12;
const SAMPLE = 18;

/** A series the legend names: its `data-series`, and its colour and dashes as drawn. */
export interface LegendKey {
  name: string;
  colour: string;
  dash: string;
}

/**
 * A copy of `svg` whose every element carries its computed paint, so it draws the same as an
 * image (the CSS Modules and the theme's variables do not travel); the pointer's marks
 * (`data-png="skip"`: the crosshair, the dots, a drag) are left out. Pure DOM: tested in jsdom.
 */
export function standalone(svg: SVGSVGElement): SVGSVGElement {
  const copy = svg.cloneNode(true) as SVGSVGElement;
  const from = [svg, ...svg.querySelectorAll('*')];
  const to = [copy, ...copy.querySelectorAll('*')];
  from.forEach((source, i) => {
    const target = to[i];
    if (!(target instanceof SVGElement)) return;
    const style = getComputedStyle(source);
    for (const name of PAINT) {
      const value = style.getPropertyValue(name);
      if (value !== '') target.setAttribute(name, value);
      // An inline style would win, and its theme variables do not travel.
      target.style.removeProperty(name);
    }
  });
  for (const skipped of copy.querySelectorAll('[data-png="skip"]')) skipped.remove();
  copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  return copy;
}

/** The legend of the chart: each `data-series` once, in its drawn colour (stroke, else fill; an area
 *  with `data-filled` has an edge of the page's colour, so its fill). */
export function legendOf(svg: SVGSVGElement): LegendKey[] {
  const keys = new Map<string, LegendKey>();
  for (const element of svg.querySelectorAll('[data-series]')) {
    const name = element.getAttribute('data-series') ?? '';
    if (name === '' || keys.has(name)) continue;
    const style = getComputedStyle(element);
    const stroke = style.getPropertyValue('stroke');
    const edged = stroke !== '' && stroke !== 'none' && !element.hasAttribute('data-filled');
    const colour = edged ? stroke : style.getPropertyValue('fill');
    keys.set(name, { name, colour, dash: style.getPropertyValue('stroke-dasharray') });
  }
  return [...keys.values()];
}

/** "Equity_2026-12-19.png" from a chart's title. */
export function pngFileName(title: string, now: Date): string {
  const safe = title.replace(/[^A-Za-z0-9!._-]+/g, '_').replace(/^_+|_+$/g, '') || 'chart';
  return `${safe}_${now.toISOString().slice(0, 10)}.png`;
}

function image(svg: SVGSVGElement): Promise<HTMLImageElement> {
  const url = URL.createObjectURL(
    new Blob([new XMLSerializer().serializeToString(svg)], { type: 'image/svg+xml' }),
  );
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('the browser could not draw the chart'));
    };
    img.src = url;
  });
}

/**
 * Save the chart as a PNG (UT6): its title on top, then its legend (each series' colour and
 * name), then the chart, on the theme's background at the screen's pixel ratio.
 */
export async function downloadChartPng(svg: SVGSVGElement, title: string): Promise<void> {
  const ratio = window.devicePixelRatio || 1;
  const width = svg.viewBox.baseVal.width || svg.clientWidth;
  const height = svg.viewBox.baseVal.height || svg.clientHeight;
  const root = getComputedStyle(document.documentElement);
  const page = getComputedStyle(svg);
  const font = page.getPropertyValue('font-family');
  const legend = legendOf(svg);
  const head = PAD + TITLE_PX + (legend.length > 0 ? PAD + LEGEND_PX : 0) + PAD;
  const copy = standalone(svg);
  copy.setAttribute('width', String(width));
  copy.setAttribute('height', String(height));
  const drawn = await image(copy);

  const canvas = document.createElement('canvas');
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round((head + height) * ratio);
  const ctx = canvas.getContext('2d');
  if (ctx === null) throw new Error('the browser could not draw the chart');
  ctx.scale(ratio, ratio);
  ctx.fillStyle = root.getPropertyValue('--color-bg').trim() || '#ffffff';
  ctx.fillRect(0, 0, width, head + height);
  ctx.textBaseline = 'middle';
  ctx.fillStyle = root.getPropertyValue('--color-text-strong').trim() || '#000000';
  ctx.font = `600 ${String(TITLE_PX)}px ${font}`;
  ctx.fillText(title, PAD, PAD + TITLE_PX / 2);
  ctx.font = `${String(LEGEND_PX)}px ${font}`;
  let left = PAD;
  const y = PAD + TITLE_PX + PAD + LEGEND_PX / 2;
  for (const key of legend) {
    ctx.strokeStyle = key.colour;
    ctx.lineWidth = 2;
    const dashes = key.dash
      .split(/[\s,]+/)
      .map(Number.parseFloat)
      .filter(Number.isFinite);
    ctx.setLineDash(dashes);
    ctx.beginPath();
    ctx.moveTo(left, y);
    ctx.lineTo(left + SAMPLE, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = root.getPropertyValue('--color-text').trim() || '#000000';
    ctx.fillText(key.name, left + SAMPLE + 6, y);
    left += SAMPLE + 6 + ctx.measureText(key.name).width + PAD * 2;
  }
  ctx.drawImage(drawn, 0, head, width, height);
  await downloadImage(canvas, pngFileName(title, new Date()));
}
